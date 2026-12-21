"""00929 復華台灣科技優息（特選臺灣上市上櫃科技優息指數，編製規則 V2.2.1）定期審核預測。

採樣：上市櫃 11 個科技相關產業普通股，排除創新板、全額交割／變更交易、自由流通 < 10%。
流動性：①近 12 月成交值前 20% 或 12 個月中 ≥ 8 個月自由流通週轉率 ≥ 3%；②近 1 月成交值非後 20%；③市值前 200 大且 ≥ 50 億。
指標：EWMA 波動度(λ=0.94)、3 年平均殖利率、5 年股利變異係數、5 年−3 月平均本益比各刪最差 10%；連 3 年 ROE > 0；6 月排除生效前已除息的年配股。
排序：股息殖利率；12 月優先納入近 4 季配息 ≥ 2 次者。前 35 名納入、65 名後刪除、36～65 名既有優先；6 月最多換 24 檔、12 月 16 檔。
"""
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import predict_00919 as p
import predict_00940 as m

BASE = os.path.dirname(os.path.abspath(__file__))
IND = ["半導體業", "電腦及週邊設備業", "光電業", "通訊網路業", "電子零組件", "電子通路業", "資訊服務業", "其他電子業",
       "生技醫療業", "綠能環保", "數位雲端"]
N, TOP_IN, KEEP = 50, 35, 65
REVIEWS = {
    "2025-12": dict(cut="2025-12-09", eff="2025-12-29", june=False, cap=16,
                    adds="2330 2393 2454 3008 3563 3680 4915 4966 5536 6188 6488 6548 6561 6803 8422 8454",
                    dels="2451 3078 3617 4961 6197 6206", new_date="2026-04-07"),
    "2026-06": dict(cut="2026-06-09", eff="2026-06-29", june=True, cap=24,
                    adds="2317 2352 2356 2376 2377 2379 2382 2412 3023 3045 3231 3706 4904 5269 5434 5469 6139 6191 6409 6691 8069 8112",
                    dels="2324 2330 2353 2385 2393 2439 2454 3005 3036 3680 4938 5388 6147 6176 6188 6239 6412 6488 6561 6803 8016 8454",
                    new_date="2026-07-07"),
    "2026-12": dict(cut="2026-12-09", eff="2026-12-29", june=False, cap=16, old_date="2026-12-09"),
}
DEFAULT = dict(yld="fy", yavg="tse", months="calendar", pct="pass", prio="strict", top200="seq", split=True)
_C = {}


def data():
    if "px" not in _C:
        D = m.data()
        _C.update(D)
        pe = pd.concat([m.read_csv(f) for f in sorted(os.listdir(m.PD)) if re.fullmatch(r"PE_YIELD_\d{4}\.csv", f)], ignore_index=True)
        pe.columns = ["code", "name", "date", "pe", "yld"]
        pe = pe[pe["code"].isin(D["ind"].index[D["ind"]["tse_ind"].isin(IND)])].copy()
        pe["date"] = pd.to_datetime(pe["date"])
        pe["pe"], pe["yld"] = m.num(pe["pe"]), m.num(pe["yld"])
        _C["pe"] = pe
        h = m.read_hold()
        h.columns = ["code", "name", "m", "shares", "dir", "mgr", "big", "rel"]
        for c in ["dir", "mgr", "big", "rel"]:
            h[c] = m.num(h[c]).fillna(0)
        h["ff"] = (1 - (h["dir"] + h["mgr"] + h["big"] + h["rel"]) / 100).clip(lower=0)
        _C["ff"] = h.drop_duplicates(["code", "m"]).set_index(["code", "m"])["ff"].unstack("m")
    return _C


def existing(P):
    new = set(holdings(P["new_date"]))
    return (new - set(P["adds"].split())) | set(P["dels"].split()), new


def holdings(date):
    h = pd.read_csv(os.path.join(BASE, "data", "holdings.csv"), dtype=str, encoding="utf-8-sig")
    return h[(h["etf"] == "00929") & (h["type"] == "stock") & (h["date"] == date)]["code"].tolist()


def run(tag, opt=None):
    o = {**DEFAULT, **(opt or {})}
    P, D = REVIEWS[tag], data()
    cut, eff = pd.Timestamp(P["cut"]), pd.Timestamp(P["eff"])
    old, new = existing(P) if P.get("adds") else (set(holdings(P["old_date"])), None)
    px, ind = D["px"], D["ind"]
    # --- 採樣範圍 ---
    tech = ind.index[ind["tse_ind"].isin(IND) & ~ind["name"].str.contains(r"-創$", na=False, regex=True)]
    U = px[(px["date"] == cut) & px["code"].isin(tech)].set_index("code").copy()
    U = U[~U.index.isin(D["full"].get(cut, set()))]
    prev = (cut.to_period("M") - 1).strftime("%Y/%m")
    ff = D["ff"].reindex(columns=[c for c in D["ff"].columns if c <= prev]).ffill(axis=1)
    U["ff"] = ff.iloc[:, -1].reindex(U.index).fillna(1)
    U = U[U["ff"] >= 0.10]
    U["產業"] = ind["tse_ind"].reindex(U.index)
    U["既有"] = U.index.isin(old)
    n = len(U)
    # --- 流動性 ---
    h = px[px["code"].isin(U.index) & (px["date"] <= cut)]
    if o["months"] == "calendar":          # 截止日前 12 個完整月
        end = cut.to_period("M").start_time - pd.Timedelta(days=1)
    else:                                  # 截止日往回推
        end = cut
    s12, s1 = end - pd.DateOffset(months=12), end - pd.DateOffset(months=1)
    w = h[(h["date"] > s12) & (h["date"] <= end)].copy()
    if o["months"] == "calendar":
        w["m"] = w["date"].dt.to_period("M")
        last = w[w["m"] == w["m"].max()]
    else:
        w["m"] = [11 - int((end.to_period("M") - d.to_period("M")).n) if d.day <= end.day else 12 - int((end.to_period("M") - d.to_period("M")).n) for d in w["date"]]
        last = w[w["date"] > s1]
    U["值12"] = w.groupby("code")["val"].sum()
    U["值1"] = last.groupby("code")["val"].sum()
    t = w.groupby(["code", "m"])["turn"].sum().unstack("m")
    U["達標月數"] = (t.div(U["ff"], axis=0) >= 3).sum(axis=1)
    U["L1"] = (U["值12"].rank(ascending=False) <= n * 0.2) | (U["達標月數"] >= 8)
    U["L2"] = U["值1"].rank(ascending=False) <= n * 0.8
    U["市值名次"] = U["mcap"].rank(ascending=False)
    if o["top200"] == "seq":               # 通過前兩項後才排市值
        U["市值名次"] = U["mcap"].where(U["L1"] & U["L2"]).rank(ascending=False)
    U["L3"] = (U["市值名次"] <= 200) & (U["mcap"] >= 5000)
    U["流動性"] = U["L1"] & U["L2"] & U["L3"]
    # --- 波動度 ---
    a = h.pivot(index="date", columns="code", values="adj").sort_index()
    r = np.log(a).diff().iloc[-252:]
    lam = 0.94
    wt = pd.Series(lam ** np.arange(len(r) - 1, -1, -1), index=r.index)
    U["波動"] = np.sqrt((r ** 2).mul(wt, axis=0).sum() / r.notna().mul(wt, axis=0).sum())
    # --- 股利 ---
    div = m.div_asof(D["div"], cut)
    div = div[div["code"].isin(U.index) & (div["year"] != "")].copy()
    div["year"] = div["year"].astype(int)
    sp = p.split_events(px, U.index, cut)
    div["fac"] = [1 / np.prod([x for d_, x in sp.get(c, []) if d_ > b]) for c, b in zip(div["code"], div["board"])]
    div["c2"] = div["cash"] * (div["fac"] if o["split"] else 1)
    fy = div.groupby(["code", "year"])["c2"].sum().unstack("year").reindex(U.index)
    fyr = cut.year - 1
    U["股價"] = U["mcap"] * 1000 / U["shares"]
    dy = fy.get(fyr)
    pay = div[(div["c2"] > 0) & (div["board"] > cut - pd.DateOffset(months=12))]
    if o["yld"] == "l4":                   # 近 4 季（12 個月內決議）合計
        dy = pay.groupby("code")["c2"].sum().reindex(U.index)
    U["年度股利"] = dy
    eps = D["fin"]["eps"].unstack("q").reindex(U.index)
    ey = {y: eps.reindex(columns=[f"{y}/{q}" for q in ("03", "06", "09", "12")]).sum(axis=1, min_count=4) for y in range(2021, cut.year)}
    miss = fy.get(fyr).isna()
    if o["yld"] == "fy" and miss.any():    # 還沒公布：EPS × 近 3 年平均發放率
        pr = pd.concat([(fy.get(y) / ey[y]).where(ey[y] > 0) for y in range(fyr - 3, fyr) if y in ey and y in fy], axis=1).mean(axis=1)
        U.loc[miss, "年度股利"] = (ey[fyr] * pr)[miss].clip(lower=0)
    U["預估股利"] = miss
    U["殖利率"] = U["年度股利"] / U["股價"] * 100
    U["近4季次數"] = pay.groupby("code").size().reindex(U.index).fillna(0)
    yrs = list(range(fyr - 4, fyr + 1))
    f5 = fy.reindex(columns=yrs).fillna(0)
    U["CV"] = f5.std(axis=1, ddof=0) / f5.mean(axis=1).replace(0, np.nan)
    pe = D["pe"][D["pe"]["date"] <= cut]
    if o["yavg"] == "tse":
        U["3年殖利率"] = pe[pe["date"] > cut - pd.DateOffset(years=3)].groupby("code")["yld"].mean()
    elif o["yavg"] == "yearend":           # 各年度股利 ÷ 該年底股價
        ym = pe[pe["date"].dt.year.isin(range(cut.year - 3, cut.year))]
        U["3年殖利率"] = ym.sort_values("date").groupby(["code", ym["date"].dt.year])["yld"].last().groupby("code").mean()
    else:                                  # 近 3 個年度股利 ÷ 現價
        U["3年殖利率"] = fy.reindex(columns=range(fyr - 2, fyr + 1)).fillna(0).mean(axis=1) / U["股價"] * 100
    U["PE5"] = pe[pe["date"] > cut - pd.DateOffset(years=5)].groupby("code")["pe"].mean()
    U["PE3m"] = pe[pe["date"] > cut - pd.DateOffset(months=3)].groupby("code")["pe"].mean()
    U["PE差"] = U["PE5"] - U["PE3m"]
    roe = D["fin"]["roe"].unstack("q").reindex(U.index)
    ry = pd.DataFrame({y: roe.reindex(columns=[f"{y}/{q}" for q in ("03", "06", "09", "12")]).sum(axis=1, min_count=4) for y in range(fyr - 2, fyr + 1)})
    U["ROE3年"] = (ry > 0).all(axis=1)
    # TEJ ROE(A) 含少數股權；歸屬母公司虧損（全年 EPS ≤ 0）也算 ROE 非正
    U["ROE3年"] &= ~pd.DataFrame({y: ey[y] <= 0 for y in range(fyr - 2, fyr + 1)}).any(axis=1)
    # --- 指標篩選 ---
    B = U[U["流動性"]] if o["pct"] == "pass" else U
    k = len(B) * 0.9
    U["F波動"] = B["波動"].rank() <= k
    U["F殖利率"] = B["3年殖利率"].rank(ascending=False) <= k
    U["FCV"] = B["CV"].rank() <= k
    U["FPE"] = B["PE差"].rank(ascending=False) <= k
    U["FROE"] = U["ROE3年"]
    U["F除息"] = True
    if P["june"]:
        ex = m.ex_div_dates(pd.Timestamp(cut.year, 1, 1), px)
        ex = set(ex[(ex["date"] >= pd.Timestamp(cut.year, 1, 1)) & (ex["date"] < eff)]["code"])
        ann = div.sort_values("board").groupby("code")["type"].last().reindex(U.index) == "A0"
        # TEJ 的 A0 不分「年度」和「下半年」；半年／季配公司的年底那次以公開資訊觀測站申報的所屬期間判斷
        f = f"股利所屬期間_{fyr - 1911}.csv"
        if os.path.exists(os.path.join(m.PD, f)):
            g = m.read_csv(f)
            g = g[(pd.to_datetime(g["董事會日期"], errors="coerce") <= cut) & ~g["所屬期間"].isin(["年度", ""])]
            U["申報非年配"] = U.index.isin(set(g["代號"]))
            ann &= ~U["申報非年配"]
        U["F除息"] = ~(ann & U.index.isin(ex))
    F = ["F波動", "F殖利率", "FCV", "FPE", "FROE", "F除息"]
    for f in F:
        U[f] = U[f].eq(True)
    U["合格"] = U["流動性"] & U[F].all(axis=1) & (U["殖利率"] > 0)
    C = U[U["合格"]].copy()
    C["優先"] = (C["近4季次數"] >= 2) if (not P["june"] and o["prio"] == "strict") else False
    C = C.sort_values(["優先", "殖利率"], ascending=False)
    C["排名"] = np.arange(1, len(C) + 1)
    U["排名"] = C["排名"]
    # --- 緩衝區 ---
    sel = list(C.index[C["排名"] <= TOP_IN])
    mid = C[(C["排名"] > TOP_IN) & (C["排名"] <= KEEP)]
    sel += (list(mid.index[mid["既有"]]) + list(mid.index[~mid["既有"]]))[:max(0, N - len(sel))]
    sel += [c for c in C.index if c not in sel and not C.loc[c, "既有"]][:max(0, N - len(sel))]
    ins = [c for c in sel if c not in old]
    if len(ins) > P["cap"]:                # 超過換股上限：留排名最好的新股，由既有成分股補回
        drop = sorted(ins, key=lambda c: C.loc[c, "排名"])[P["cap"]:]
        back = [c for c in C.index if c in old and c not in sel]
        back += sorted([c for c in old if c not in C.index and c in U.index], key=lambda c: -(U.loc[c, "殖利率"] if U.loc[c, "殖利率"] == U.loc[c, "殖利率"] else 0))
        sel = [c for c in sel if c not in drop] + back[:len(drop)]
    res = dict(U=U, C=C, sel=set(sel), old=old, new=new, n=n, o=o, cut=cut)
    if new:
        res["hit"] = len(res["sel"] & new)
    return res


FAIL = ["L1", "L2", "L3", "F波動", "F殖利率", "FCV", "FPE", "FROE", "F除息"]


def fund(date=None):
    """00929 每日持股（股票列），欄位 date, code, qty, weight。"""
    if "fund" not in _C:
        L = [pd.read_csv(os.path.join(BASE, "data", f), dtype=str, encoding="utf-8-sig") for f in ("holdings_history.csv", "holdings.csv")]
        h = pd.concat([x[(x["etf"] == "00929") & (x["type"] == "stock")] for x in L]).drop_duplicates(["date", "code"], keep="last")
        h["qty"], h["weight"] = m.num(h["qty"]), m.num(h["weight"])
        _C["fund"] = h[["date", "code", "qty", "weight"]]
    h = _C["fund"]
    return h if date is None else h[h["date"] == date].set_index("code")


def waterfall(raw, cap):
    """超過上限的部分依其餘成分股權重比例重新分配；上限合計不足 1 回傳 None。"""
    if cap.sum() < 1:
        return None
    w = raw / raw.sum()
    fixed = pd.Series(False, index=w.index)
    for _ in range(len(w)):
        over = (w > cap + 1e-12) & ~fixed
        if not over.any():
            break
        fixed |= over
        w[fixed] = cap[fixed]
        w[~fixed] = raw[~fixed] / raw[~fixed].sum() * (1 - cap[fixed].sum())
    return w


def weights(r, codes=None, opt=None):
    """截止日權重。股息殖利率加權＋上限；(市值 6%, 流通 15%) 每次放寬 (0.5%, 1.25%)，市值到 10% 為止，再調降資產倍數。"""
    o = dict(share="sel", relax=True, mult=1.2, step=250e8, five=True, **{})
    o.update(opt or {})
    U, px, cut = r["U"], data()["px"], r["cut"]
    W = U.loc[sorted(codes or r["sel"])].copy()
    q = px[(px["date"] > cut - pd.DateOffset(months=3)) & (px["date"] <= cut)]
    base = W.index if o["share"] == "sel" else U.index
    adv = q[q["code"].isin(base)].groupby("code")["val"].mean()
    ffm = (U["mcap"] * U["ff"]).loc[base]
    W["流通占比"], W["成交占比"] = (ffm / ffm.sum()).reindex(W.index), (adv / adv.sum()).reindex(W.index)
    f = fund(f"{cut:%Y-%m-%d}")
    p0 = px[px["date"] == cut].set_index("code")
    p0 = p0["mcap"] * 1000 / p0["shares"]
    aum = (f["qty"] * p0.reindex(f.index)).sum() / (f["weight"].sum() / 100)
    W["cap5"] = 5 * (W["流通占比"] + W["成交占比"]) / 2 if o["five"] else 1.0
    lim = [(0.06 + 0.005 * k, 0.15 + 0.0125 * k, o["mult"]) for k in range(9 if o["relax"] else 1)]
    lim += [(lim[-1][0], lim[-1][1], round(x, 2)) for x in np.arange(o["mult"] - 0.05, 0.999, -0.05)] if o["relax"] else []
    for a, b, k in lim:
        pre = np.ceil(aum * k / o["step"]) * o["step"]
        W["cap規模"] = np.minimum(a * W["mcap"], b * W["mcap"] * W["ff"]) * 1e6 / pre
        W["上限"] = W[["cap5", "cap規模"]].min(axis=1).clip(upper=0.10)
        w = waterfall(W["殖利率"], W["上限"])
        if w is not None:
            break
    else:
        w = W["上限"] / W["上限"].sum()
    W["權重"] = w
    W["原始"] = W["殖利率"] / W["殖利率"].sum()
    W["卡上限"] = np.where(w >= W["上限"] - 1e-9, np.where(W["上限"] >= 0.1, "10%", np.where(W["cap5"] < W["cap規模"], "5倍", "規模")), "")
    return W, dict(aum=aum, pre=pre, a=a, b=b, mult=k)


def actual(r, date, p_date=None):
    """實際持股換回指定日收盤價的權重（預設截止日），消除過渡期股價漲跌；期間拆股換算股數。"""
    px = data()["px"]
    f = fund(date)
    d = pd.Timestamp(p_date) if p_date else r["cut"]
    p0 = px[px["date"] == d].set_index("code")
    v = f["qty"] * (p0["mcap"] * 1000 / p0["shares"]).reindex(f.index)
    return v / v.sum()


def why(r, c):
    U = r["U"]
    if c not in U.index:
        return "不在採樣範圍"
    bad = [f for f in FAIL if not U.loc[c, f]]
    return "未過 " + ",".join(bad) if bad else f"排名 {U.loc[c, '排名']:.0f}"


def show(tag, r):
    U, s, new, old = r["U"], r["sel"], r["new"], r["old"]
    nm = data()["ind"]["name"]
    A, Dl = new - old, old - new
    print(f"\n=== {tag} 採樣 {r['n']}、流動性 {int(U['流動性'].sum())}、合格 {len(r['C'])}；命中 {r['hit']}/50；納入 {len((s - old) & A)}/{len(A)}、剔除 {len((old - s) & Dl)}/{len(Dl)}")
    for lab, S in (("漏", new - s), ("多", s - new)):
        for c in sorted(S):
            x = U.loc[c] if c in U.index else None
            print(lab, c, nm.get(c, ""), "既有" if c in old else "新", why(r, c),
                  "" if x is None else f"殖利率{x['殖利率']:.2f} 次數{x['近4季次數']:.0f} CV{x['CV']:.2f} PE差{x['PE差']:.1f} 波動{x['波動'] * 100:.2f} 3y{x['3年殖利率']:.2f} 市值名次{x['市值名次']:.0f}")


if __name__ == "__main__":
    for t in ["2026-06", "2025-12"]:
        show(t, run(t))
    r = run("2026-12")
    nm = data()["ind"]["name"]
    print("\n=== 2026-12 納入", [c + nm[c] for c in sorted(r["sel"] - r["old"])], "剔除", [c + nm[c] for c in sorted(r["old"] - r["sel"])])
