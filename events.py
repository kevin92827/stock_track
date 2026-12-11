"""重要事件日曆：美國總經、聯準會、台灣總經、台指期／選擇權結算日、輝達與台積電，時間一律換成台灣時間。

    python events.py        重抓官方日程並寫 data/events.json（每天排程也會呼叫 update()）

來源（全部是官方公開資料；抓不到時沿用上次存的結果）：
  美國 BLS／Census：白宮 OMB「Principal Federal Economic Indicators」年度發布表（PFEI），每年手動更新下方 PFEI。
                   BLS、FRED 官網擋程式下載，所以不自動抓。
  美國 BEA（GDP、PCE）：bea.gov 發布行事曆 ICS 檔（自動）。
  聯準會 FOMC：federalreserve.gov 會議日程頁（自動）。
  ISM 製造業 PMI：每月第一個工作日 10:00（美東）公布，依規則推算。
  台灣總經：主計總處「預告發布時間表」網頁內嵌的各部會 12 個月日程（自動）。
  央行理監事會、台積電法說會、輝達財報：官方公布前依往年慣例推算，下方 MANUAL 手動維護，est=True 代表推算。
  結算日：期交所規則推算（月選擇權與台指期第三個週三、週選擇權每週三與每週五，遇休市順延）。
  台積電月營收：每月 10 日以前公告；已公告的用 monthly_revenue.csv 的實際日期時間。
"""

import csv
import datetime as dt
import json
import os
import re
import time
from zoneinfo import ZoneInfo

import requests

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "data", "events.json")
CACHE = os.path.join(BASE, "data", "events_cache.json")   # 自動抓的官方日程，抓不到時沿用
REV_PATH = os.path.join(BASE, "data", "monthly_revenue.csv")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
NY, TW = ZoneInfo("America/New_York"), ZoneInfo("Asia/Taipei")
START = "2026-10-01"   # 日曆起點（主計總處日程從這個月開始）

# 白宮 OMB 2027 年主要經濟指標發布表（FY2027 PFEI，2026/10 公布）：{指標: [1～12 月的發布日]}
# https://www.whitehouse.gov/wp-content/uploads/2026/10/FY2027-PFEI.pdf ；隔年的表通常 9～10 月公布，公布後加在這裡
PFEI = {
    2027: {
        "nfp": [8, 5, 5, 2, 7, 4, 2, 6, 3, 8, 5, 3],
        "cpi": [13, 11, 10, 13, 12, 10, 14, 11, 14, 14, 10, 10],
        "ppi": [14, 12, 12, 14, 13, 11, 15, 10, 10, 15, 12, 15],
        "retail": [15, 17, 16, 16, 14, 16, 16, 16, 16, 15, 16, 15],
    },
}
PFEI_INFO = {  # 代號: (標題, 類別, 重要度 1~3, 美東時間)
    "nfp": ("美國非農就業", "美國總經", 3, "08:30"),
    "cpi": ("美國 CPI", "美國總經", 3, "08:30"),
    "ppi": ("美國 PPI", "美國總經", 2, "08:30"),
    "retail": ("美國零售銷售", "美國總經", 2, "08:30"),
}
PFEI_SRC = "白宮 OMB 主要經濟指標發布表"

# 官方公布前的推算日期（est=True）。公布後把日期改掉、est 改 False
MANUAL = [
    # 央行理監事會：每年 3、6、9、12 月，多在第三個週四；決議新聞稿約 16:00、記者會 16:30
    {"date": "2026-12-17", "time": "16:00", "tz": "TW", "title": "央行理監事會決議", "cat": "台灣總經", "star": 3, "est": True,
     "note": "依往年慣例推算（3、6、9、12 月第三個週四），以央行公告為準"},
    {"date": "2027-03-18", "time": "16:00", "tz": "TW", "title": "央行理監事會決議", "cat": "台灣總經", "star": 3, "est": True,
     "note": "依往年慣例推算，以央行公告為準"},
    {"date": "2027-06-17", "time": "16:00", "tz": "TW", "title": "央行理監事會決議", "cat": "台灣總經", "star": 3, "est": True,
     "note": "依往年慣例推算，以央行公告為準"},
    {"date": "2027-09-16", "time": "16:00", "tz": "TW", "title": "央行理監事會決議", "cat": "台灣總經", "star": 3, "est": True,
     "note": "依往年慣例推算，以央行公告為準"},
    {"date": "2027-12-16", "time": "16:00", "tz": "TW", "title": "央行理監事會決議", "cat": "台灣總經", "star": 3, "est": True,
     "note": "依往年慣例推算，以央行公告為準"},
    # 台積電法說會：1、4、7、10 月中旬的週四 14:00（2026/1/15 是週四）
    {"date": "2027-01-14", "time": "14:00", "tz": "TW", "title": "台積電法說會（2026 Q4）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算（1、4、7、10 月中旬週四 14:00），以台積電公告為準"},
    {"date": "2027-04-15", "time": "14:00", "tz": "TW", "title": "台積電法說會（2027 Q1）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算，以台積電公告為準"},
    {"date": "2027-07-15", "time": "14:00", "tz": "TW", "title": "台積電法說會（2027 Q2）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算，以台積電公告為準"},
    {"date": "2027-10-14", "time": "14:00", "tz": "TW", "title": "台積電法說會（2027 Q3）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算，以台積電公告為準"},
    # 輝達財報：美股收盤後（美東 16:20 新聞稿、17:00 電話會議），台灣是隔天清晨；日期約一個月前公布
    {"date": "2027-02-24", "time": "16:20", "tz": "NY", "title": "輝達財報（FY2027 Q4）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算（2 月最後一個週三），輝達約一個月前公布日期"},
    {"date": "2027-05-26", "time": "16:20", "tz": "NY", "title": "輝達財報（FY2028 Q1）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算（5 月最後一個週三）"},
    {"date": "2027-08-25", "time": "16:20", "tz": "NY", "title": "輝達財報（FY2028 Q2）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算（8 月最後一個週三）"},
    {"date": "2027-11-17", "time": "16:20", "tz": "NY", "title": "輝達財報（FY2028 Q3）", "cat": "公司", "star": 3, "est": True,
     "note": "依往年慣例推算（11 月第三個週三）"},
]

# 主計總處預告發布時間表要收的項目：(名稱關鍵字, 顯示標題, 重要度)
DGBAS_ITEMS = [
    ("海關進出口貿易初步統計", "台灣出口（財政部）", 3),
    ("外銷訂單統計", "台灣外銷訂單（經濟部）", 2),
    ("景氣指標－景氣對策信號", "台灣景氣燈號（國發會）", 2),
    ("消費者物價指數", "台灣 CPI（主計總處）", 2),
    ("國民所得概估統計", "台灣 GDP 概估（主計總處）", 3),
    ("國內生產毛額、國民所得、經濟成長率及平減指數", "台灣 GDP 修正與經濟預測（主計總處）", 2),
    ("台灣採購經理人指數", "台灣 PMI（國發會）", 2),
]


def to_tw(date, time, tz):
    """(日期, 時間, 時區 NY/TW) -> 台灣時間的 (日期, 時間)"""
    if tz == "TW":
        return date, time
    t = dt.datetime.fromisoformat(f"{date}T{time}").replace(tzinfo=NY).astimezone(TW)
    return t.date().isoformat(), t.strftime("%H:%M")


def ev(date, time, tz, title, cat, star, src, est=False, note=""):
    d, t = to_tw(date, time, tz)
    return {"date": d, "time": t, "title": title, "cat": cat, "star": star, "src": src, "est": est,
            "note": note, "us": f"{date} {time} 美東" if tz == "NY" else ""}


# ---------------------------------------------------------------- 自動抓的官方日程
def fetch_bea():
    """BEA ICS -> [(UTC datetime 字串, 標題)]"""
    r = requests.get("https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics", headers=UA, timeout=60)
    r.raise_for_status()
    out = []
    for block in r.text.replace("\r\n ", "").split("BEGIN:VEVENT")[1:]:
        s = re.search(r"SUMMARY:(.*)", block)
        d = re.search(r"DTSTART[^:]*:(\d{8}T\d{6}Z?)", block)
        if s and d:
            out.append((d.group(1), s.group(1).replace("\\,", ",").replace("\\;", ";").strip()))
    if not out:
        raise ValueError("BEA ICS 沒有事件")
    return out


def fetch_fomc():
    """聯準會會議日程 -> [{"year", "month", "days", "sep"}]；sep=True 是有經濟預測（點陣圖）的會議"""
    r = requests.get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", headers=UA, timeout=60)
    r.raise_for_status()
    t = r.text
    out = []
    for y in re.findall(r"(\d{4}) FOMC Meetings", t):
        i = t.find(f"{y} FOMC Meetings")
        j = t.find("FOMC Meetings", i + 20)
        part = t[i:j if j > 0 else len(t)]
        for m in re.finditer(r'fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<', part, re.S):
            out.append({"year": int(y), "month": m.group(1).strip(), "days": m.group(2).strip()})
    if not out:
        raise ValueError("FOMC 頁面格式改了")
    return out


def fetch_dgbas():
    """主計總處預告發布時間表（全部機關）-> {"start": [民國年, 月], "list": [{"name", "dept", "months": [[{date,time,notice}], ...]}]}"""
    s = requests.Session()
    s.headers.update(UA)
    r = s.get("https://www.stat.gov.tw/News_NoticeCalendar.aspx",
              params={"n": "3717", "page": 1, "PageSize": 1000, "year": dt.date.today().year - 1911,
                      "month": dt.date.today().month, "Dept": "all", "_Showtype": 0}, timeout=60)
    r.raise_for_status()
    i = r.text.find("var VueData = ")
    if i < 0:   # 偶爾回傳沒有資料的頁面，再試一次
        time.sleep(5)
        r = s.get(r.url, timeout=60)
        i = r.text.find("var VueData = ")
    if i < 0:
        raise ValueError("主計總處頁面沒有日程資料（格式改了或暫時異常）")
    v = json.JSONDecoder().raw_decode(r.text[i + len("var VueData = "):])[0]
    keep = [k for k, *_ in DGBAS_ITEMS]
    return {"start": [v["year"], v["month"]],
            "list": [{"name": x["name"], "dept": x["DeptName"], "months": x["timedatas"]} for x in v["list"] if x["name"] in keep]}


def refresh_cache():
    """重抓三個官方日程；個別失敗就沿用舊的。回傳訊息"""
    cache = {}
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    msgs = []
    for key, fn in (("bea", fetch_bea), ("fomc", fetch_fomc), ("dgbas", fetch_dgbas)):
        try:
            data = fn()
            # 主計總處只給從某個月起 12 個月：舊的月份保留下來，新的覆蓋
            if key == "dgbas" and cache.get("dgbas"):
                data = merge_dgbas(cache["dgbas"], data)
            cache[key] = data
            cache[key + "_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
            msgs.append(f"{key} OK")
        except Exception as e:
            msgs.append(f"{key} 失敗（沿用 {cache.get(key + '_at', '無')}）：{type(e).__name__} {e}"[:200])
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    os.replace(tmp, CACHE)
    return "、".join(msgs)


def dgbas_rows(d):
    """主計總處日程 -> [(西元日期 or None, 日期原文, 時間, 資料期, 名稱)]"""
    y, m = d["start"][0] + 1911, d["start"][1]
    out = []
    for it in d["list"]:
        for k, cell in enumerate(it["months"]):
            yy, mm = y + (m - 1 + k) // 12, (m - 1 + k) % 12 + 1
            for x in cell:
                day = re.match(r"(\d+)", x["date"] or "")
                date = f"{yy}-{mm:02d}-{int(day.group(1)):02d}" if day else None
                out.append((date, x["date"], x["time"] or "", x.get("notice") or "", it["name"]))
    return out


def merge_dgbas(old, new):
    """把舊快取裡、新資料起始月以前的發布紀錄併進來（存成單一清單格式）"""
    first = f"{new['start'][0] + 1911}-{new['start'][1]:02d}"
    rows = [r for r in (old.get("rows") or dgbas_rows(old)) if r[0] and r[0][:7] < first] + dgbas_rows(new)
    return {"start": new["start"], "list": new["list"], "rows": rows}


# ---------------------------------------------------------------- 規則推算
def holidays():
    from compute_cutoff import HOLIDAYS
    return HOLIDAYS


def trading(d, hol):
    return d.weekday() < 5 and d.isoformat() not in hol


def settlements(start, end, hol):
    """台指期／台指選擇權結算日：月（第三個週三）、週三週選、週五週選；遇休市順延到下一個交易日"""
    out = []
    d = start
    while d <= end:
        if d.weekday() in (2, 4):
            third_wed = d.weekday() == 2 and 15 <= d.day <= 21
            x = d
            while not trading(x, hol):
                x += dt.timedelta(days=1)
            if third_wed:
                out.append(ev(x.isoformat(), "13:30", "TW", "台指期、台指選擇權月結算", "結算日", 3, "期交所規則推算",
                              note="最後結算價：台股收盤前 30 分鐘加權指數簡單平均" + ("；原結算日休市，順延" if x != d else "")))
            else:
                kind = "週三" if d.weekday() == 2 else "週五"
                out.append(ev(x.isoformat(), "13:30", "TW", f"台指選擇權{kind}週結算", "結算日", 1, "期交所規則推算",
                              note="原結算日休市，順延" if x != d else ""))
        d += dt.timedelta(days=1)
    return out


def us_business_day(d):
    """美國工作日（只排除週末與元旦、勞動節等會落在月初的假日）"""
    if d.weekday() >= 5:
        return False
    if (d.month, d.day) == (1, 1):
        return False
    if d.month == 9 and d.weekday() == 0 and d.day <= 7:   # 勞動節：9 月第一個週一
        return False
    if d.month == 7 and d.day == 4:
        return False
    return True


def ism(start, end):
    out = []
    y, m = start.year, start.month
    while dt.date(y, m, 1) <= end:
        d = dt.date(y, m, 1)
        while not us_business_day(d):
            d += dt.timedelta(days=1)
        if start <= d <= end:
            out.append(ev(d.isoformat(), "10:00", "NY", "美國 ISM 製造業 PMI", "美國總經", 2, "ISM 規則推算（每月第一個工作日）"))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def tsmc_revenue(start, end, hol):
    """台積電月營收：已公告用實際日期時間，未來依「每月 10 日（遇假日提前）」推算"""
    out, done = [], set()
    if os.path.exists(REV_PATH):
        with open(REV_PATH, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if r["code"] == "2330" and r["announce_date"] and r["announce_date"] >= start.isoformat():
                    out.append(ev(r["announce_date"], (r["announce_time"] or "")[:5], "TW", f"台積電 {int(r['revenue_month'][5:])} 月營收",
                                  "公司", 2, "公開資訊觀測站", note=f"月增 {float(r['mom']):+.1f}%、年增 {float(r['yoy']):+.1f}%"))
                    done.add(r["announce_date"][:7])
    y, m = start.year, start.month
    while dt.date(y, m, 1) <= end:
        if f"{y}-{m:02d}" not in done:
            d = dt.date(y, m, 10)
            while not trading(d, hol):
                d -= dt.timedelta(days=1)
            prev = 12 if m == 1 else m - 1
            if d >= dt.date.today():
                out.append(ev(d.isoformat(), "", "TW", f"台積電 {prev} 月營收", "公司", 2, "推算", est=True,
                              note="多在每月 10 日前後、盤中或收盤後公告（近期約 14:30）"))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


# ---------------------------------------------------------------- 組合
MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                      "September", "October", "November", "December"], 1)}


def build():
    cache = {}
    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            cache = json.load(f)
    hol = holidays()
    start = dt.date.fromisoformat(START)
    end = dt.date(max(PFEI), 12, 31)
    out = []

    for y, tab in PFEI.items():
        for key, days in tab.items():
            title, cat, star, t = PFEI_INFO[key]
            for m, d in enumerate(days, 1):
                if d:
                    out.append(ev(f"{y}-{m:02d}-{d:02d}", t, "NY", title, cat, star, PFEI_SRC))

    for stamp, title in cache.get("bea", []):
        u = dt.datetime.strptime(stamp.rstrip("Z"), "%Y%m%dT%H%M%S").replace(tzinfo=dt.timezone.utc).astimezone(NY)
        if title.startswith("GDP ("):   # 排除 GDP by County／by State 這類地區統計
            name, star = "美國 GDP" + ("（初值）" if "Advance" in title else "（修正）" if "Second" in title else "（終值）" if "Third" in title else ""), 3 if "Advance" in title else 2
        elif title.startswith("Personal Income and Outlays"):
            name, star = "美國 PCE 物價（個人所得支出）", 3
        else:
            continue
        out.append(ev(u.date().isoformat(), u.strftime("%H:%M"), "NY", name, "美國總經", star, "BEA 發布行事曆", note=title))

    for mt in cache.get("fomc", []):
        mon = mt["month"].split("/")[-1]
        days = re.findall(r"\d+", mt["days"])
        if mon not in MONTHS or not days:
            continue
        last = int(days[-1])
        mm = MONTHS[mon]
        # 跨月會議（例如 April/May 30-1）：決議日在後面那個月
        d = dt.date(mt["year"], mm, last)
        sep = "*" in mt["days"]
        out.append(ev(d.isoformat(), "14:00", "NY", "FOMC 利率決議" + ("（含經濟預測、點陣圖）" if sep else ""), "聯準會", 3,
                      "聯準會會議日程", note="主席記者會在決議後 30 分鐘（美東 14:30）"))
        out.append(ev((d + dt.timedelta(days=21)).isoformat(), "14:00", "NY", "FOMC 會議紀要", "聯準會", 2,
                      "依慣例推算（決議後三週）", est=True))

    dg = cache.get("dgbas")
    if dg:
        titles = {k: (t, s) for k, t, s in DGBAS_ITEMS}
        for date, raw, t, notice, name in (dg.get("rows") or dgbas_rows(dg)):
            if not date:
                continue
            title, star = titles[name]
            if "修正" in notice:   # 年度修正（例如出口統計每年兩次）
                title, star = title + "年度修正", 1
            notice = re.sub(r"\((\d{3})(\d{2})\)", lambda m: f"({m.group(1)}年{int(m.group(2))}月)", notice)
            before = "以前" in raw
            out.append(ev(date, t, "TW", title, "台灣總經", star, "主計總處預告發布時間表", est=before,
                          note=(f"資料期 {notice.strip('()')}" if notice else "") + ("；官方只公布「這天以前」，實際日期未定" if before else "")))

    out += settlements(start, end, hol)
    out += ism(start, end)
    out += tsmc_revenue(start, end, hol)
    for m in MANUAL:
        out.append(ev(m["date"], m["time"], m["tz"], m["title"], m["cat"], m["star"], "推算" if m["est"] else "官方公告",
                      est=m["est"], note=m.get("note", "")))

    out = [e for e in out if e["date"] >= START]
    seen, uniq = set(), []
    for e in sorted(out, key=lambda e: (e["date"], e["time"] or "99", -e["star"], e["title"])):
        k = (e["date"], e["title"])
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    return uniq


def update():
    msg = refresh_cache()
    evs = build()
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(evs, f, ensure_ascii=False, indent=0)
    os.replace(tmp, OUT)
    return f"{len(evs)} 筆事件；{msg}"


def load():
    if not os.path.exists(OUT):
        return []
    with open(OUT, encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(update())
