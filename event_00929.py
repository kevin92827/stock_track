"""00929 歷次定期審核的換股績效：以基金實際持股變化為交易量，計算三段報酬並依「調整量 ÷ 20 日均量」分組。

段落（皆為收盤價、還原價）：
  前5天   = 第1調整日前6日收盤 → 前1日收盤（提前卡位）
  調整期間 = 前1日收盤 → 第8調整日收盤（基金實際買賣的8天）
  調整後5天 = 第8調整日收盤 → 其後第5日收盤（看會不會回吐）
報酬為個股本身的還原價報酬（不扣大盤）。均量 = 進場日（前6日）往前 20 個交易日的平均成交張數，進場當下就知道。
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import predict_00929 as q

EVENTS = {"2025-06": "2025-06-26", "2025-12": "2025-12-26", "2026-06": "2026-06-26"}   # 第1調整日（持股檔股數開始變動）
DAYS, PRE, POST = 8, 5, 5
BINS = [0, 25, 50, 100, 200, 400, np.inf]
LABELS = ["<25%", "25-50%", "50-100%", "100-200%", "200-400%", ">400%"]


def holdings(etf):
    L = [pd.read_csv(os.path.join(q.BASE, "data", f), dtype=str, encoding="utf-8-sig") for f in ("holdings_history.csv", "holdings.csv")]
    h = pd.concat([x[(x["etf"] == etf) & (x["type"] == "stock")] for x in L]).drop_duplicates(["date", "code"], keep="last")
    h["qty"] = q.m.num(h["qty"])
    qt = h.pivot(index="date", columns="code", values="qty").fillna(0)
    qt.index = pd.to_datetime(qt.index)
    return qt


def events(qt):
    """檔數增加的日子 = 第 1 調整日；檔數回落的前一天 = 最後調整日（尚未回落 = 進行中）。"""
    n = (qt > 0).sum(axis=1)
    out = {}
    for d in n.index[n.diff() > 0]:
        after = n.loc[d:]
        drop = after.index[after < after.iloc[0]]
        end = n.index[n.index.get_loc(drop[0]) - 1] if len(drop) else None
        out[f"{d:%Y-%m}"] = (d, end)
    return out


def prices():
    """TEJ 還原價接上 data/prices.csv 的官方漲跌幅（TEJ 最後一天之後）。"""
    px = q.data()["px"]
    adj = px.pivot(index="date", columns="code", values="adj").sort_index()
    vol = px.pivot(index="date", columns="code", values="vol").sort_index()
    p = pd.read_csv(os.path.join(q.BASE, "data", "prices.csv"), dtype=str)
    p["date"] = pd.to_datetime(p["date"])
    p = p[p["date"] > adj.index.max()]
    if len(p):
        r = (q.m.num(p["pct"]) / 100).groupby([p["date"], p["code"]]).last().unstack()
        v = (q.m.num(p["volume"]) / 1000).groupby([p["date"], p["code"]]).last().unstack()
        ext = adj.iloc[[-1]].reindex(columns=adj.columns.union(r.columns))
        for d in r.index:
            ext.loc[d] = ext.iloc[-1] * (1 + r.loc[d].reindex(ext.columns))
        adj = pd.concat([adj, ext.iloc[1:]]).sort_index()
        vol = pd.concat([vol, v]).sort_index()
    return adj, vol


def build(etf="00929"):
    D = q.data()
    nm = D["ind"]["name"]
    adj, vol = prices()
    cal = list(adj.index)
    qt = holdings(etf)
    EV = events(qt) if etf != "00929" else {k: (pd.Timestamp(v), None) for k, v in EVENTS.items()}
    rows = []
    for tag, (d1, dend) in EV.items():
        i1 = cal.index(pd.Timestamp(d1))
        if etf == "00929":
            dend = cal[i1 + DAYS - 1]
        live = dend is None
        if live:
            dend = min(cal[-1], qt.index.max())
        i8 = cal.index(dend)
        t_in, t0, t8 = cal[i1 - PRE - 1], cal[i1 - 1], cal[i8]
        t_out = cal[i8 + POST] if i8 + POST < len(cal) else None
        h0 = qt.loc[qt.index[qt.index < pd.Timestamp(d1)].max()]
        if live:                                   # 進行中：剔除股 = 股數已明顯減少；調整量依已完成天數外推
            h8 = qt.loc[dend]
            done = sum(1 for x in qt.index if pd.Timestamp(d1) <= x <= dend)
            ratio = (h8 / h0.replace(0, np.nan))
            gone = set(ratio.index[ratio < 0.8])
        else:
            h8 = qt.loc[qt.index[qt.index > dend].min()] if (qt.index > dend).any() else qt.loc[dend]
        codes = sorted(set(h0.index[h0 > 0]) | set(h8.index[h8 > 0]))
        adv = vol.loc[:t_in].iloc[-20:].mean()
        for c in codes:
            if c not in adj:
                continue
            a = adj[c]
            if live:
                if h0.get(c, 0) == 0:
                    kind, dq = "納入", None
                elif c in gone:
                    kind, dq = "剔除", -h0[c] / 1000
                else:
                    kind, dq = "續留", None
                if kind == "納入":
                    dq = h8[c] / 1000 * 8 / done        # 依已完成天數外推全部買進量
                elif kind == "續留":
                    dq = (h8[c] - h0[c]) / 1000 * 8 / done
            else:
                dq = (h8.get(c, 0) - h0.get(c, 0)) / 1000
                kind = "納入" if h0.get(c, 0) == 0 else "剔除" if h8.get(c, 0) == 0 else ("續留加碼" if dq > 0 else "續留減碼")
            r = dict(ETF=etf, 期別=tag, 進行中=live, 代號=c, 名稱=nm.get(c, ""), 類別=kind, 方向="買" if dq > 0 else "賣",
                     調整張數=round(dq), 均量張數=round(adv.get(c, np.nan)), 進場日=t_in.date(), 調整開始前日=t0.date(),
                     調整結束日=t8.date(), 出場日=t_out.date() if t_out is not None else None)
            r["調整量/均量%"] = abs(dq) / adv.get(c, np.nan) * 100
            for lab, s_, e_ in (("前5天", t_in, t0), ("調整期間", t0, t8), ("調整後5天", t8, t_out), ("前5天+調整期間", t_in, t8)):
                r[f"{lab}報酬%"] = (a[e_] / a[s_] - 1) * 100 if e_ is not None else np.nan
            rows.append(r)
    R = pd.DataFrame(rows)
    R["均量比分組"] = pd.cut(R["調整量/均量%"], BINS, labels=LABELS, right=False)
    return R


def stats(R, keys):
    cols = [c for c in R.columns if c.endswith("報酬%")]
    out = []
    for k, g in R.groupby(keys, observed=True):
        k = k if isinstance(k, tuple) else (k,)
        d = dict(zip(keys, k))
        d["檔數"] = len(g)
        for c in cols:
            s = g[c].dropna()
            sgn = 1 if g["方向"].iloc[0] == "買" or "方向" not in keys else -1
            d[f"{c}_平均"] = s.mean()
            d[f"{c}_中位數"] = s.median()
            if True:
                d[f"{c}_順向勝率%"] = (np.sign(s) == sgn).mean() * 100
                d[f"{c}_t值"] = s.mean() / (s.std(ddof=1) / np.sqrt(len(s))) if len(s) > 2 else np.nan
        out.append(d)
    return pd.DataFrame(out)


if __name__ == "__main__":
    R = build()
    os.makedirs(q.m.OUT, exist_ok=True)
    path = os.path.join(q.m.OUT, "00929_歷史換股績效.xlsx")
    with pd.ExcelWriter(path) as w:
        R.round(3).to_excel(w, sheet_name="01_每檔明細", index=False)
        stats(R, ["方向", "均量比分組"]).round(3).to_excel(w, sheet_name="02_方向x均量比", index=False)
        stats(R, ["方向", "類別"]).round(3).to_excel(w, sheet_name="03_方向x類別", index=False)
        stats(R, ["期別", "方向", "均量比分組"]).round(3).to_excel(w, sheet_name="04_各期x方向x均量比", index=False)
    print(path, len(R))
