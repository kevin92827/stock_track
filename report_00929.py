import os, pandas as pd, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether)

TMP = os.environ["TEMP"]; SP = os.path.dirname(os.path.abspath(__file__))
OUT = r"C:\Users\kevin\OneDrive\Desktop\新增資料夾\etf_tracker\predict_data\輸出\00929_調整期間操作建議.pdf"
P = pd.read_pickle(TMP + "/P929.pkl"); P.index = P.index.set_levels([l.str.replace("≥","≧") for l in P.index.levels])
G1 = pd.read_csv(TMP + "/grid_1.csv"); G2 = pd.read_csv(TMP + "/grid_-1.csv")
LEAD = pd.read_csv(r"C:\Users\kevin\OneDrive\Desktop\新增資料夾\etf_tracker\predict_data\輸出\00929_策略_提前天數比較.csv")
PRED = pd.read_csv(r"C:\Users\kevin\OneDrive\Desktop\新增資料夾\etf_tracker\predict_data\輸出\00929_2026-12_換股預測.csv")
PER = ["2025-06", "2025-12", "2026-06"]

# ---------- fonts ----------
fm.fontManager.addfont("C:/Windows/Fonts/msjh.ttc")
plt.rcParams["font.family"] = "Microsoft JhengHei"; plt.rcParams["axes.unicode_minus"] = False
pdfmetrics.registerFont(TTFont("JH", "C:/Windows/Fonts/msjh.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("JHB", "C:/Windows/Fonts/msjhbd.ttc", subfontIndex=0))

C = {"納入≧400%": "#2a6fdb", "納入<400%": "#8fb3ee", "剔除≧400%": "#d9534f", "剔除<400%": "#f0a8a5", "0050": "#555555"}
INK = "#222222"; MUTED = "#777777"

def style_ax(ax):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#bbbbbb"); ax.spines["bottom"].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED, labelsize=8); ax.grid(axis="y", color="#eeeeee", lw=0.8); ax.set_axisbelow(True)
    ax.axvspan(0.5, 8.5, color="#f3f3f3", zorder=0); ax.axhline(0, color="#999999", lw=0.8)

# ---------- fig 1: average path ----------
avg = P.groupby(level=1).mean()
x = list(P.columns)
fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200); style_ax(ax)
for g in ["納入≧400%", "納入<400%", "剔除≧400%", "剔除<400%", "0050"]:
    lw = 2.4 if "≧" in g else 1.4; ls = "--" if g == "0050" else "-"
    ax.plot(x, avg.loc[g, x], color=C[g], lw=lw, ls=ls)
    yv = avg.loc[g, 13]; ax.text(13.3, yv, g + (" (2期)" if g == "剔除≧400%" else ""), color=C[g], fontsize=8, va="center")
for d, lab in ((-2, "進場 前2天"), (7, "出場 第7天")):
    ax.axvline(d, color=C["納入≧400%"], lw=0.8, ls=":")
    ax.text(d, ax.get_ylim()[1], lab, color=C["納入≧400%"], fontsize=7.5, ha="center", va="bottom")
ax.text(4.5, ax.get_ylim()[0] + 0.3, "調整期間（第1–8天）", ha="center", fontsize=8, color=MUTED)
ax.set_xlim(-10, 17.5); ax.set_xticks(range(-10, 14, 2)); ax.set_xlabel("事件日（0 = 第1調整日前一天收盤）", fontsize=8, color=MUTED)
ax.set_ylabel("累積報酬 %（以第0天收盤=0）", fontsize=8, color=MUTED)
fig.tight_layout(); fig.savefig(SP + "/f1.png"); plt.close(fig)

# ---------- fig 2: per-period, adds ≧400% vs 0050 ----------
fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.4), dpi=200, sharey=True)
for ax, t in zip(axs, PER):
    style_ax(ax)
    ax.plot(x, P.loc[(t, "納入≧400%"), x], color=C["納入≧400%"], lw=2)
    if (t, "剔除≧400%") in P.index: ax.plot(x, P.loc[(t, "剔除≧400%"), x], color=C["剔除≧400%"], lw=1.6)
    ax.plot(x, P.loc[(t, "0050"), x], color=C["0050"], lw=1.2, ls="--")
    ax.set_title(t, fontsize=9, color=INK); ax.set_xticks([-10, -2, 0, 4, 8, 13])
axs[0].set_ylabel("累積報酬 %", fontsize=8, color=MUTED)
from matplotlib.lines import Line2D
fig.legend([Line2D([], [], color=C["納入≧400%"], lw=2), Line2D([], [], color=C["剔除≧400%"], lw=1.6), Line2D([], [], color=C["0050"], ls="--")],
           ["納入≧400%", "剔除≧400%（2026/6 無）", "0050"], loc="lower center", ncol=3, fontsize=8, frameon=False)
fig.tight_layout(rect=(0, 0.1, 1, 1)); fig.savefig(SP + "/f2.png"); plt.close(fig)

# ---------- reportlab ----------
S = dict(
    h1=ParagraphStyle("h1", wordWrap="CJK", fontName="JHB", fontSize=17, leading=22, spaceAfter=2),
    sub=ParagraphStyle("sub", wordWrap="CJK", fontName="JH", fontSize=8.5, leading=12, textColor=colors.HexColor(MUTED), spaceAfter=8),
    h2=ParagraphStyle("h2", wordWrap="CJK", fontName="JHB", fontSize=12, leading=16, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#1d4f9e")),
    b=ParagraphStyle("b", wordWrap="CJK", fontName="JH", fontSize=9, leading=13.5),
    li=ParagraphStyle("li", wordWrap="CJK", fontName="JH", fontSize=9, leading=13.5, leftIndent=10, bulletIndent=0),
    cap=ParagraphStyle("cap", wordWrap="CJK", fontName="JH", fontSize=7.5, leading=10.5, textColor=colors.HexColor(MUTED)),
    box=ParagraphStyle("box", wordWrap="CJK", fontName="JH", fontSize=9.5, leading=14.5),
)
def p(t, s="b"): return Paragraph(t, S[s])
def bl(items): return [Paragraph(i, S["li"], bulletText="•") for i in items]
def tbl(rows, widths, hl_rows=(), num_from=1):
    data = [[Paragraph(str(c), ParagraphStyle("c", wordWrap="CJK", fontName="JHB" if r == 0 else "JH", fontSize=8, leading=10.5,
             alignment=0 if j < num_from else 2)) for j, c in enumerate(row)] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("LINEBELOW", (0, 0), (-1, 0), 0.8, colors.HexColor("#333333")), ("LINEBELOW", (0, -1), (-1, -1), 0.5, colors.HexColor("#bbbbbb")),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    for r in range(2, len(rows), 2): st.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#f7f7f7")))
    for r in hl_rows: st.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#e3edfc")))
    t.setStyle(TableStyle(st)); return t
def boxed(flows, bg="#eef4fd", border="#2a6fdb"):
    t = Table([[flows]], colWidths=[174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(bg)), ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(border)),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t
f = lambda v: f"{(round(v,1)+0.0):+.1f}%"
def rng(a, b, g="納入≧400%", sgn=1):
    out = []
    for t in PER:
        if (t, g) not in P.index: out.append("—"); continue
        s = P.loc[(t, g)]; out.append(sgn * ((1 + s[b] / 100) / (1 + s[a] / 100) - 1) * 100)
    v = [o for o in out if o != "—"]; return out, np.mean(v), np.min(v)

st = []
st += [p("00929 換股調整期間：歷史回測與 2026/12 操作建議", "h1"),
       p("資料：00929 每日持股、TEJ 還原股價（只用原始報酬，不算超額）｜樣本：2025/6、2025/12、2026/6 三次換股｜製表日 2026/12/23", "sub")]
st.append(boxed([p("<b>結論</b>", "box"), Spacer(1, 2)] + [Paragraph(t, S["box"], bulletText="•") for t in [
    "<b>只做多「基金買進量 ≧ 20 日均量 4 倍」的納入股</b>：調整前 1～2 天收盤進場，第 5～7 天分批賣，<b>不要抱過第 8 天</b>。",
    "歷史績效（前 2 天進、第 7 天出）：+8.2% / +6.7% / +6.4%，平均 <b>+7.1%</b>，最差一期也有 +6.4%（未扣成本，來回約 0.6%）。",
    "這次前 2 天（12/22）已經過了，改用<b>前 1 天 = 12/23 收盤進場</b>：歷史上是 +7.8% / +7.2% / +5.2%，平均 +6.7%。",
    "<b>不建議放空剔除股。</b>大量剔除股只在前 4 天跌約 2%，第 4～8 天會漲回去；小量剔除股則跟著大盤漲。"]]))
st.append(Spacer(1, 8))

st.append(p("1. 這次（2026/12）的時間表與標的", "h2"))
st.append(tbl([["事件日", "日期", "動作"],
               ["前 2 天", "12/22（二）", "原訂進場點，已過"],
               ["前 1 天", "<b>12/23（三）收盤</b>", "<b>進場</b>，今天"],
               ["第 0 天", "12/24（四）", "調整前最後一個交易日（12/25 休市）"],
               ["第 1 天", "12/28（一）", "基金開始調整；若大盤急跌，可在收盤加碼"],
               ["第 5～7 天", "1/4（一）～1/6（三）", "<b>分批出場</b>（基金每天固定買約 1/8，可直接賣給它）"],
               ["第 8 天", "1/7（四）", "基金調整完畢，這天之前出清"]], [28 * mm, 42 * mm, 104 * mm], hl_rows=(2, 5), num_from=9))
st.append(Spacer(1, 3))
st.append(p("12/23 的持股檔顯示 00929 仍持有 50 檔，基金還沒開始調整。日期是依規則推算的；官方公告如果提早或延後，要重新對齊第 1 天。", "cap"))
st.append(Spacer(1, 5))
add = PRED[PRED.動作 == "納入"].sort_values("調整量/均量%", ascending=False)
rows = [["代號", "名稱", "預測排名", "預計買進（張）", "20 日均量（張）", "調整量/均量", "分類"]]
for _, r in add.iterrows():
    k = r["調整量/均量%"]; cls = "≧400% 主力" if k >= 400 else ("300～400% 備選" if k >= 300 else "不做")
    rows.append([r.代號, r.名稱, int(r.排名), f"{int(r.調整張數):,}", f"{int(r['20日均量(張)']):,}", f"{k:.0f}%", cls])
st.append(tbl(rows, [18 * mm, 20 * mm, 20 * mm, 30 * mm, 30 * mm, 26 * mm, 30 * mm], hl_rows=range(1, 8), num_from=2))
st.append(Spacer(1, 3))
st.append(p("買進量來自我的預測名單和權重，不是官方公告。7 檔預計 ≧400%（藍底），其中富邦媒（第 34 名）、華立（第 32 名）接近第 35 名的納入邊界，信心較低，可以放少一點。"
            "建議 7 檔主力等權重，神基、新應材可以小量放。", "cap"))

st.append(PageBreak())
st.append(p("2. 歷史樣態：逐日走勢", "h2"))
st.append(Image(SP + "/f1.png", width=174 * mm, height=87 * mm))
st.append(p("三期平均。灰底為調整期間（第 1～8 天）。「剔除 ≧400%」只有 2025/6、2025/12 兩期有股票。", "cap"))
st.append(Spacer(1, 4))
cols = [-5, -2, 0, 1, 2, 3, 4, 6, 8, 13]
rows = [["組別"] + ["前5天" if c == -5 else "前2天" if c == -2 else "第0天" if c == 0 else "後5天" if c == 13 else f"第{c}天" for c in cols]]
for g in ["納入≧400%", "納入<400%", "剔除≧400%", "剔除<400%", "0050"]:
    rows.append([g] + [f"{(round(avg.loc[g, c],1)+0.0):+.1f}" for c in cols])
st.append(tbl(rows, [24 * mm] + [15 * mm] * 10, hl_rows=(1,)))
st.append(Spacer(1, 5))
st += bl(["<b>基金買得很平均</b>：三期都是每天約 1/8，第 4 天收盤完成 46～49%，第 8 天完成 98～100%。",
          "<b>大量納入股的漲幅集中在第 2～6 天</b>。前 2 天常是低點（平均 -1.5%）；第 1 天容易被大盤拖累（2026/6 第 1 天 -4.4%）；第 6 天後就漲不動。",
          "<b>調整結束後沒有延續</b>：第 7 天進場、抱到結束後 5 天，三期平均 0.0%。",
          "<b>大量剔除股前 4 天被壓約 2%，後半段漲回</b>。小量剔除股跟著大盤走，2025/12 漲了 30%。"])
st.append(Spacer(1, 4))
st.append(Image(SP + "/f2.png", width=174 * mm, height=58 * mm))
st.append(p("各期分開看：三期大量納入股都是第 2 天起跳、第 6～7 天見頂。2025/12 有大盤加持（0050 第 0～8 天 +9.4%）。", "cap"))

st.append(PageBreak())
st.append(p("3. 進出場時點比較", "h2"))
st.append(p("做多大量納入股（≧400%）、等權重，未扣成本：", "b"))
rows = [["進場", "出場", "2025/6", "2025/12", "2026/6", "平均", "最差"]]
combos = [(-2, 7), (-2, 6), (-2, 8), (-1, 7), (-1, 6), (0, 7), (-5, 8), (7, 13), (8, 13)]
nm = lambda d: {-5: "前5天", -2: "前2天", -1: "前1天", 0: "第0天", 13: "結束後5天"}.get(d, f"第{d}天")
for a, b in combos:
    o, m, w = rng(a, b); rows.append([nm(a), nm(b)] + [f(v) for v in o] + [f(m), f(w)])
st.append(tbl(rows, [22 * mm, 26 * mm, 22 * mm, 22 * mm, 22 * mm, 30 * mm, 30 * mm], hl_rows=(1, 4), num_from=2))
st.append(p("藍底：首選（前 2 天 → 第 7 天）與這次可用的版本（前 1 天 → 第 7 天）。"
            "在所有進出場組合裡，「前 2 天 → 第 7 天」是最差一期最好的簡單組合。但這是從很多組合挑出來的，相鄰組合的結果也要一起看：前 1～2 天進場、第 5～8 天出場都在 +6～7%，可以視為一個區間。", "cap"))
st.append(Spacer(1, 6))
st.append(p("放空大量剔除股（≧400%，只有 2 期）：", "b"))
rows = [["進場", "出場", "2025/6", "2025/12", "平均"]]
for a, b in [(-1, 3), (-1, 4), (0, 4), (-1, 8), (4, 8)]:
    o, m, w = rng(a, b, "剔除≧400%", -1); rows.append([nm(a), nm(b), f(o[0]), f(o[1]), f(m)])
st.append(tbl(rows, [22 * mm, 26 * mm, 30 * mm, 30 * mm, 30 * mm], num_from=2))
st.append(p("放空只在前 4 天賺 1～3%，扣掉成本和借券費所剩不多；抱到調整結束反而會賠（2025/12 -2.2%）。", "cap"))
st.append(Spacer(1, 6))
st.append(p("原始策略比較：多大量納入、空大量剔除，各半資金，抱到調整結束", "b"))
rows = [["提前天數", "2025/6", "2025/12", "2026/6", "平均", "最差", "三期累積（扣成本）"]]
for d in [0, 1, 2, 3, 5]:
    r = LEAD[LEAD.提前天數 == d].iloc[0]
    rows.append([f"{d} 天", f(r["2025-06組合"]), f(r["2025-12組合"]), f(r["2026-06組合"]), f(r["平均"]), f(r["最差"]), f(r["累積扣成本"])])
st.append(tbl(rows, [22 * mm, 22 * mm, 22 * mm, 22 * mm, 24 * mm, 24 * mm, 38 * mm], hl_rows=(3,)))
st.append(p("2026/6 沒有大量剔除股，那期是 100% 做多。提前 2 天表現最好，但提前 1 天、3 天在 2026/6 都偏弱，所以前 2 天的優勢不夠穩定。"
            "另外，只做多、在第 7 天出場（上表）比這個多空策略好：避開了放空的後半段反彈，也避開了第 8 天的回落。", "cap"))

st.append(Spacer(1, 6))
st.append(p("4. 限制與方法", "h2"))
st += bl(["<b>樣本很少</b>：只有 3 期（放空只有 2 期）。最佳進出場點是從很多組合挑出來的，有過度配適的風險，建議當成區間看，不要當成精確的天數。",
          "<b>大盤影響很大</b>：報酬是原始報酬，沒有扣大盤。2025/12 那期 0050 漲了 9%，各組報酬都被推高；如果這次大盤下跌，絕對報酬會打折。",
          "<b>選股用的是事後資料</b>：回測裡的 ≧400% 是用基金實際買進量算的；這次只能用預測的買進量，名單或權重錯了，比例就會偏。",
          "<b>成本</b>：來回約 0.6%（手續費＋證交稅）。分批出場的滑價沒有算進去。",
          "<b>方法</b>：第 1 調整日 = 持股檔數增加的那天；第 0 天收盤 = 基準。均量 = 進場前 20 日平均成交張數；調整量 = 調整前後持股張數差。各組報酬是組內等權平均。"])

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=14 * mm,
                        title="00929 換股調整期間回測與操作建議")
def foot(c, d):
    c.setFont("JH", 7); c.setFillColor(colors.HexColor(MUTED)); c.drawRightString(192 * mm, 8 * mm, f"第 {d.page} 頁")
    c.drawString(18 * mm, 8 * mm, "僅供研究參考，非投資建議")
doc.build(st, onFirstPage=foot, onLaterPages=foot)
print(OUT)
