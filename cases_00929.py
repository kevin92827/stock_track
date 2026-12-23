"""00929 過往換股案例檔：每檔的調整日期、張數、占均量倍數、事件期間報酬（原始報酬，不算超額）。"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, numpy as np
import event_00929 as e

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "predict_data", "輸出", "00929_過往換股案例.xlsx")
e.PRE = 0   # 均量 = 調整開始前 20 個交易日（與 PDF 一致）
R = e.build("00929")
adj, vol = e.prices(); cal = list(adj.index); qt = e.holdings("00929")
REL = list(range(-10, 14))   # 0 = 第1調整日前一天收盤

rows, paths, summ = [], [], []
for tag, d1 in e.EVENTS.items():
    i1 = cal.index(pd.Timestamp(d1)); d = lambda k: cal[i1 - 1 + k]
    dend = d(8)
    h0 = qt.loc[qt.index[qt.index < pd.Timestamp(d1)].max()] / 1000
    h8 = qt.loc[qt.index[qt.index > dend].min()] / 1000
    sub = R[R.期別 == tag]
    for _, r in sub.iterrows():
        c = r.代號; a = adj[c]
        ret = lambda s, t: (a[d(t)] / a[d(s)] - 1) * 100
        k = r["調整量/均量%"] / 100
        rows.append({
            "期別": tag, "代號": c, "名稱": r.名稱, "類別": r.類別, "方向": r.方向,
            "調整開始日": d(1).date(), "調整結束日": d(8).date(), "調整期間": f"{d(1):%Y/%m/%d}-{d(8):%Y/%m/%d}", "調整交易日數": 8,
            "調整前持股張數": round(h0.get(c, 0)), "調整後持股張數": round(h8.get(c, 0)), "調整張數": r.調整張數,
            "20日均量張數": r.均量張數, "調整量/日均量(倍)": round(k, 2), "每日調整量/日均量(倍)": round(k / 8, 2),
            "均量倍數分組": "≥4倍" if k >= 4 else "2-4倍" if k >= 2 else "1-2倍" if k >= 1 else "<1倍",
            "前5天收盤日": d(-5).date(), "前2天收盤日": d(-2).date(), "第0天收盤日": d(0).date(),
            "前5天到第0天%": ret(-5, 0), "前2天到第0天%": ret(-2, 0), "第0到第4天%": ret(0, 4), "第4到第8天%": ret(4, 8),
            "調整期間%(第0到第8天)": ret(0, 8), "前5天到第8天%": ret(-5, 8), "前2天到第7天%": ret(-2, 7), "前1天到第7天%": ret(-1, 7),
            "調整後5天%(第8到第13天)": ret(8, 13),
            "0050同期調整期間%": (adj["0050"][d(8)] / adj["0050"][d(0)] - 1) * 100,
        })
        p = {"期別": tag, "代號": c, "名稱": r.名稱, "類別": r.類別, "調整量/日均量(倍)": round(k, 2)}
        p.update({f"D{x:+d}" if x else "D0": (a[d(x)] / a[d(0)] - 1) * 100 for x in REL}); paths.append(p)
    b = adj["0050"]
    g = pd.DataFrame([x for x in rows if x["期別"] == tag])
    big = g[(g.類別 == "納入") & (g["調整量/日均量(倍)"] >= 4)]; bigd = g[(g.類別 == "剔除") & (g["調整量/日均量(倍)"] >= 4)]
    summ.append({"期別": tag, "調整開始日": d(1).date(), "調整結束日": d(8).date(), "前2天收盤日": d(-2).date(),
                 "納入檔數": (g.類別 == "納入").sum(), "剔除檔數": (g.類別 == "剔除").sum(),
                 "續留加碼檔數": (g.類別 == "續留加碼").sum(), "續留減碼檔數": (g.類別 == "續留減碼").sum(),
                 "納入≥4倍檔數": len(big), "剔除≥4倍檔數": len(bigd),
                 "納入≥4倍 調整期間%": big["調整期間%(第0到第8天)"].mean(), "納入≥4倍 前2天到第7天%": big["前2天到第7天%"].mean(),
                 "剔除≥4倍 調整期間%": bigd["調整期間%(第0到第8天)"].mean() if len(bigd) else np.nan,
                 "0050 調整期間%": (b[d(8)] / b[d(0)] - 1) * 100})

C = pd.DataFrame(rows).sort_values(["期別", "類別", "調整量/日均量(倍)"], ascending=[True, True, False])
PTH = pd.DataFrame(paths).set_index(["期別", "代號"]).loc[C.set_index(["期別", "代號"]).index].reset_index()
S = pd.DataFrame(summ)
num = lambda df: df.round({c: 2 for c in df.columns if ("%" in c or c.startswith("D")) and df[c].dtype.kind == "f"})
with pd.ExcelWriter(OUT) as w:
    num(S).to_excel(w, sheet_name="01_各期總覽", index=False)
    num(C).to_excel(w, sheet_name="02_每檔案例", index=False)
    num(C[C["調整量/日均量(倍)"] >= 4]).to_excel(w, sheet_name="03_4倍以上案例", index=False)
    num(PTH).to_excel(w, sheet_name="04_每日累積報酬", index=False)
    for ws in w.book.worksheets:
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = max(8, min(24, len(str(col[0].value)) * 1.6 + 2))
print(OUT, len(C)); print(S.round(2).to_string())
