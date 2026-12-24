"""調整期間外資（與投信、自營）對作量：≥4 倍納入/剔除股，逐日外資買賣超 vs 基金當日買賣量。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, numpy as np, event_00929 as e
pd.set_option("display.width", 250)
FR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "predict_data")
fr = pd.concat([pd.read_csv(os.path.join(FR_DIR, f"FR_{y}.csv"), dtype=str, encoding="utf-8-sig") for y in (2025, 2026)])
fr["date"] = pd.to_datetime(fr["年月日"]); num = lambda s: pd.to_numeric(s.str.replace(",", ""), errors="coerce")
for c, n in (("外資買賣超(千股)", "外資"), ("投信買賣超(千股)", "投信"), ("自營買賣超(千股)", "自營")): fr[n] = num(fr[c])
fr = fr.set_index(["代號", "date"])[["外資", "投信", "自營"]]; LAST = fr.index.get_level_values(1).max()
e.PRE = 0; adj, vol = e.prices(); cal = list(adj.index)
rows = []
for etf in ("00929", "00919"):
    R = e.build(etf); R["k"] = R["調整量/均量%"] / 100; qt = e.holdings(etf) / 1000
    evs = {t: (pd.Timestamp(d), None) for t, d in e.EVENTS.items()} if etf == "00929" else e.events(qt)
    for t, (d1, de) in evs.items():
        i1 = cal.index(d1); N = 8 if (etf == "00929" or de is None) else cal.index(de) - i1 + 1
        if d1 > LAST: continue
        for _, r in R[(R.期別 == t) & R.類別.isin(["納入", "剔除"]) & (R.k >= 4)].iterrows():
            sgn = 1 if r.類別 == "納入" else -1
            for k in range(-5, N + 6):
                if i1 - 1 + k >= len(cal) or cal[i1 - 1 + k] > LAST: break
                d, dp = cal[i1 - 1 + k], cal[i1 - 2 + k]
                fund = qt[r.代號].get(d, np.nan) - qt[r.代號].get(dp, np.nan) if r.代號 in qt else np.nan
                x = fr.loc[(r.代號, d)] if (r.代號, d) in fr.index else pd.Series({"外資": np.nan, "投信": np.nan, "自營": np.nan})
                rows.append(dict(ETF=etf, 期別=t, N=N, 代號=r.代號, 名稱=r.名稱, 類別=r.類別, 倍數=r.k, 均量=r.均量張數, 事件日=k,
                                 相對結束=k - N, 基金=fund * sgn, 外資=x["外資"] * sgn, 投信=x["投信"] * sgn, 自營=x["自營"] * sgn, 成交量=vol[r.代號].get(d, np.nan)))
D = pd.DataFrame(rows)   # 已乘方向：基金>0 = 基金順向；外資<0 = 外資對作
D["階段"] = np.where(D.事件日 <= 0, "調整前", np.where(D.事件日 <= D.N, "調整中", "調整後"))
D.to_pickle(os.environ["TEMP"] + "/FRD.pkl")
print(D.groupby(["ETF", "期別", "類別"]).代號.nunique().to_string())
