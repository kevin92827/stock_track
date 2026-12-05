"""回補非主動式 ETF 在 holdings.csv 開始之前的每日持股（最早到 FLOOR），存到 data/holdings_history.csv。
主動式 ETF 的歷史另外由 backfill_active.py 存在 data/active_history.csv。build_site.py 會把兩個檔一起載入給 ETF 日曆用。

    python backfill_history.py          從 holdings.csv 第一天往回抓到 FLOOR；連續 30 個平日查無資料就當作上市前
    python backfill_history.py --prices 補 FLOOR 到 prices.csv 第一天之間的每日成交股數，存到 data/prices_history.csv
                                        （只存 ETF 持股會用到的股票，給日曆算「變動占當天成交量」）
已經抓過的日子會跳過，中斷後重跑會接著抓。
"""

import csv
import datetime as dt
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from etfs import ETFS
from sources import FETCHERS
from update import FIELDS, to_rows

BASE = os.path.dirname(os.path.abspath(__file__))
HOLD_PATH = os.path.join(BASE, "data", "holdings.csv")
OUT_PATH = os.path.join(BASE, "data", "holdings_history.csv")
PX_PATH = os.path.join(BASE, "data", "prices.csv")
PXH_PATH = os.path.join(BASE, "data", "prices_history.csv")
FLOOR = dt.date(2025, 1, 2)   # 2025 年第一個交易日
STOP_AFTER = 30


def first_dates():
    first = {}
    with open(HOLD_PATH, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["kind"] != "主動" and (r["etf"] not in first or r["date"] < first[r["etf"]]):
                first[r["etf"]] = r["date"]
    return first


def load_done():
    done = set()
    if os.path.exists(OUT_PATH):
        with open(OUT_PATH, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                done.add((r["etf"], r["date"]))
    return done


def fetch_retry(fetch, fund_id, day):
    for k in range(4):
        try:
            return fetch(fund_id, day)
        except Exception as e:
            err = e
            time.sleep(3 * (k + 1))
    raise err


def walk(etf, start, done, write):
    """從 start 前一天往回抓到 FLOOR，或連續 STOP_AFTER 個平日查無資料（上市前）為止。"""
    fetch, day, misses, got, errs = FETCHERS[etf[2]], dt.date.fromisoformat(start), 0, 0, 0
    floor = FLOOR.isoformat()
    while misses < STOP_AFTER and day > FLOOR:
        day -= dt.timedelta(days=1)
        if day.weekday() >= 5:
            continue
        try:
            res = fetch_retry(fetch, etf[4], day)
        except Exception as e:
            errs += 1
            print(f"{etf[0]} {day} 錯誤：{e}"[:120], flush=True)
            if errs >= 20:
                print(f"{etf[0]} 錯誤太多，停止", flush=True)
                break
            continue
        if not res or not any(r[0] == "stock" for r in res[1]):
            misses += 1
            continue
        misses = 0
        # 有些官網查 X 日回傳的是 X 前一個交易日的持股，所以每個平日都要查，重複的不寫
        date, rows = res
        if date >= start or date < floor or (etf[0], date) in done:
            continue
        done.add((etf[0], date))
        write(to_rows(etf, date, rows))
        got += 1
    print(f"{etf[0]} 完成：新增 {got} 天，最早 {min((d for e, d in done if e == etf[0]), default='-')}", flush=True)


def main():
    first, done = first_dates(), load_done()
    new = not os.path.exists(OUT_PATH)
    f = open(OUT_PATH, "a", encoding="utf-8-sig" if new else "utf-8", newline="")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader()
    lock = threading.Lock()

    def write(rows):
        with lock:
            w.writerows(rows)
            f.flush()

    by_issuer = {}
    for e in ETFS:
        if e[3] != "主動" and e[0] in first:
            by_issuer.setdefault(e[2], []).append(e)
    with ThreadPoolExecutor(len(by_issuer)) as pool:
        for fut in [pool.submit(lambda g: [walk(e, first[e[0]], done, write) for e in g], g) for g in by_issuer.values()]:
            fut.result()
    f.close()


def backfill_prices():
    import prices
    with open(PX_PATH, encoding="utf-8-sig", newline="") as f:
        px_first = min(r["date"] for r in csv.DictReader(f))
    done = set()
    if os.path.exists(PXH_PATH):
        with open(PXH_PATH, encoding="utf-8-sig", newline="") as f:
            done = {r["date"] for r in csv.DictReader(f)}
    new = not os.path.exists(PXH_PATH)
    f = open(PXH_PATH, "a", encoding="utf-8-sig" if new else "utf-8", newline="")
    w = csv.writer(f)
    if new:
        w.writerow(["date", "code", "volume"])
    day = FLOOR
    while day.isoformat() < px_first:
        if day.weekday() < 5 and day.isoformat() not in done:
            try:
                q = prices.quotes(day)
            except Exception as e:
                print(day, "錯誤", e, flush=True)
                time.sleep(10)
                continue
            # 只留一般股票（4 碼數字），ETF 持股不會有其他代號
            w.writerows([day.isoformat(), c, v["volume"]] for c, v in sorted(q.items())
                        if len(c) == 4 and c.isdigit() and v["volume"])
            f.flush()
            print(day, len(q), flush=True)
        day += dt.timedelta(days=1)
    f.close()


if __name__ == "__main__":
    import sys
    backfill_prices() if "--prices" in sys.argv else main()
