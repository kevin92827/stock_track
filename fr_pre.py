"""換股前外資累計買賣超 vs 調整期間報酬、外資對作比例。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd, numpy as np, event_00929 as e
from scipy import stats
pd.set_option("display.width", 250)
FR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "predict_data")
fr = pd.concat([pd.read_csv(os.path.join(FR, f"FR_{y}.csv"), dtype=str, encoding="utf-8-sig") for y in (2025, 2026)])
fr["date"] = pd.to_datetime(fr["年月日"]); fr["外資"] = pd.to_numeric(fr["外資買賣超(千股)"].str.replace(",", ""), errors="coerce")
F = fr.pivot_table(index="date", columns="代號", values="外資", aggfunc="last")
e.PRE = 0; adj, vol = e.prices(); cal = list(adj.index); LAST = F.index.max()
rows = []
for etf in ("00929", "00919"):
    R = e.build(etf); R["k"] = R["調整量/均量%"] / 100; qt = e.holdings(etf) / 1000
    evs = {t: (pd.Timestamp(d), None) for t, d in e.EVENTS.items()} if etf == "00929" else e.events(qt)
    for t, (d1, de) in evs.items():
        if d1 > LAST: continue
        i1 = cal.index(d1); live = etf != "00929" and de is None
        N = 8 if (etf == "00929" or live) else cal.index(de) - i1 + 1
        iend = min(i1 - 1 + N, cal.index(LAST)); d0 = cal[i1 - 1]
        for _, r in R[(R.期別 == t) & R.類別.isin(["納入", "剔除"])].iterrows():
            c = r.代號; s = 1 if r.類別 == "納入" else -1
            if c not in F: continue
            pre20 = F[c].reindex(cal[i1 - 20:i1]).sum()          # 第 -19~0 天（20 日）外資累計
            pre60 = F[c].reindex(cal[i1 - 60:i1]).sum()
            dur = F[c].reindex(cal[i1:iend + 1]).sum()
            fund = (qt[c].get(cal[iend], 0) - qt[c].get(d0, 0)) if c in qt else np.nan
            a = adj[c]
            rows.append(dict(ETF=etf, 期別=t, 進行中=live, 代號=c, 名稱=r.名稱, 類別=r.類別, 倍數=r.k, 均量=r.均量張數, 調整量=abs(r.調整張數),
                             外資前20日=pre20 * s, 外資前60日=pre60 * s, 前20日占調整量=pre20 * s / abs(r.調整張數) * 100, 前20日占均量=pre20 * s / r.均量張數 * 100,
                             期間外資對作=-dur * s / abs(fund) * 100 if fund else np.nan,
                             前20日報酬=(a[d0] / a[cal[i1 - 21]] - 1) * 100 * s,
                             調整期間報酬=(a[cal[iend]] / a[d0] - 1) * 100, 前1到結束報酬=(a[cal[iend]] / a[cal[i1 - 2]] - 1) * 100,
                             m0050=(adj["0050"][cal[iend]] / adj["0050"][d0] - 1) * 100))
X = pd.DataFrame(rows); X.to_pickle(os.environ["TEMP"] + "/FRpre.pkl")
