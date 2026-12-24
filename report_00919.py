"""00919 換股調整期間回測 PDF。先跑 a919.py / b919.py 產生 A00919.pkl、B00919.pkl（TEMP）。"""
import os, pandas as pd, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.lines import Line2D
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

TMP = os.environ["TEMP"]; SP = TMP
OUT = r"C:\Users\kevin\OneDrive\Desktop\新增資料夾\etf_tracker\predict_data\輸出\00919_調整期間回測報告.pdf"
A = pd.read_pickle(TMP + "/A00919.pkl"); B = pd.read_pickle(TMP + "/B00919.pkl")
R, EV, P, DONE = A["R"], A["EV"], A["P"].copy(), A["DONE"]; H, L = B["H"], B["L"]
P.index = P.index.set_levels([l.str.replace("≥", "≧") for l in P.index.levels])
LIVE = "2026-12"
fm.fontManager.addfont("C:/Windows/Fonts/msjh.ttc")
plt.rcParams["font.family"] = "Microsoft JhengHei"; plt.rcParams["axes.unicode_minus"] = False
pdfmetrics.registerFont(TTFont("JH", "C:/Windows/Fonts/msjh.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("JHB", "C:/Windows/Fonts/msjhbd.ttc", subfontIndex=0))
GA, GB, DA, DB = "納入≧4倍", "納入<4倍", "剔除≧4倍", "剔除<4倍"
C = {GA: "#2a6fdb", GB: "#8fb3ee", DA: "#d9534f", DB: "#f0a8a5", "0050": "#555555"}
INK, MUTED = "#222222", "#777777"

def style_ax(ax, end=8):
    for s in ("top", "right"): ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#bbbbbb"); ax.spines["bottom"].set_color("#bbbbbb")
    ax.tick_params(colors=MUTED, labelsize=8); ax.grid(axis="y", color="#eeeeee", lw=0.8); ax.set_axisbelow(True)
    ax.axvspan(0.5, end + 0.5, color="#f3f3f3", zorder=0); ax.axhline(0, color="#999999", lw=0.8)

def seg(t, g, a, b, a_end=False, b_end=True, sgn=1):
    """a、b 為事件日；*_end=True 代表相對結束日（結束日 = 第 N 天）。"""
    if (t, g) not in P.index: return np.nan
    N = EV[t]["N"]; s = P.loc[(t, g)]
    aa = N + a if a_end else a; bb = N + b if b_end else b
    if pd.isna(s.get(bb)) or pd.isna(s.get(aa)): return np.nan
    return sgn * ((1 + s[bb] / 100) / (1 + s[aa] / 100) - 1) * 100

# ---------- 圖 1：完成三期平均 ----------
avg = P.loc[DONE].groupby(level=1).mean(); x = list(range(-10, 16))
fig, ax = plt.subplots(figsize=(7.2, 3.5), dpi=200); style_ax(ax)
for g in [GA, GB, DA, DB, "0050"]:
    ax.plot(x, avg.loc[g, x], color=C[g], lw=2.4 if "≧" in g else 1.4, ls="--" if g == "0050" else "-")
    ax.text(15.3, avg.loc[g, 15], g, color=C[g], fontsize=8, va="center")
ax.text(4.5, ax.get_ylim()[0] + 0.3, "調整期間（2025/12、2026/6 為第1–8天；2025/5 為第1–10天）", ha="center", fontsize=7.5, color=MUTED)
ax.set_xlim(-10, 19); ax.set_xticks(range(-10, 16, 2))
ax.set_xlabel("事件日（0 = 第1調整日前一天收盤）", fontsize=8, color=MUTED); ax.set_ylabel("累積報酬 %", fontsize=8, color=MUTED)
fig.tight_layout(); fig.savefig(SP + "/g1.png"); plt.close(fig)

# ---------- 圖 2：各期（含進行中） ----------
PER = DONE + [LIVE]
fig, axs = plt.subplots(1, 4, figsize=(7.4, 2.4), dpi=200, sharey=True)
for ax, t in zip(axs, PER):
    style_ax(ax, EV[t]["N"] or 8)
    for g, lw, ls in ((GA, 2, "-"), (DA, 1.5, "-"), ("0050", 1.1, "--")):
        if (t, g) in P.index:
            s = P.loc[(t, g), x].dropna(); ax.plot(s.index, s.values, color=C[g], lw=lw, ls=ls)
    ax.set_title(t + ("（進行中）" if t == LIVE else f"（{EV[t]['N']}天）"), fontsize=8.5, color=INK); ax.set_xticks([-10, 0, 8, 15])
axs[0].set_ylabel("累積報酬 %", fontsize=8, color=MUTED)
fig.legend([Line2D([], [], color=C[GA], lw=2), Line2D([], [], color=C[DA], lw=1.5), Line2D([], [], color=C["0050"], ls="--")],
           [GA, DA, "0050"], loc="lower center", ncol=3, fontsize=8, frameon=False)
fig.tight_layout(rect=(0, 0.1, 1, 1)); fig.savefig(SP + "/g2.png"); plt.close(fig)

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
p = lambda t, s="b": Paragraph(t, S[s])
bl = lambda items: [Paragraph(i, S["li"], bulletText="•") for i in items]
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
f = lambda v: "—" if pd.isna(v) else f"{(round(v, 1) + 0.0):+.1f}%"

main = [seg(t, GA, 0, 0) for t in DONE]
post = [seg(t, GA, 0, 5, a_end=True) for t in DONE]
live_add = P.loc[(LIVE, GA)].dropna(); live_day = int(live_add.index.max()); live_m = P.loc[(LIVE, "0050")].dropna().iloc[-1]
liveD = P.loc[(LIVE, DA)].dropna().iloc[-1]
st = [p("00919 換股調整期間：歷史回測報告", "h1"),
      p("資料：00919 每日持股、TEJ 還原股價（只用原始報酬，不算超額）｜樣本：2025/5、2025/12、2026/6 三次完成的換股，加上進行中的 2026/12｜製表日 2026/12/24", "sub")]
st.append(boxed([p("<b>結論</b>", "box"), Spacer(1, 2)] + [Paragraph(t, S["box"], bulletText="•") for t in [
    f"<b>00919 的樣態不穩定。</b>大量納入股（買進量 ≧ 20 日均量 4 倍）從第 0 天收盤抱到調整結束日，三期分別是 "
    f"{f(main[0])} / {f(main[1])} / <b>{f(main[2])}</b>，只有 2026/6 那期大賺。",
    f"進行中的 2026/12 到第 {live_day} 天（12/23）已經 <b>{f(live_add.iloc[-1])}</b>，同期 0050 {f(live_m)}，跟 2026/6 很像。最近兩期很強，2025 年兩期卻是小賠。",
    "跟 00929 比：00929 三期都賺 6～8%，00919 平均雖然是正的，但三期裡有兩期小賠，<b>不能當成每期都穩賺的策略</b>。",
    f"<b>調整結束後不要抱。</b>結束日到結束後 5 天：{f(post[0])} / {f(post[1])} / {f(post[2])}。",
    "<b>放空剔除股不划算。</b>只有前半段小賺 0.5～3%，後半段常會反彈；抱到結束日，2025/5 那期會賠 6.3%。",
    "<b>這一期：</b>今天（12/24）是第 7 天，預計 12/28 結束。已經有部位的話，12/24～12/28 分批賣出，不要抱過結束日；現在才進場只剩 1～2 天，歷史上這段幾乎沒有報酬。"]]))
st.append(Spacer(1, 8))

st.append(p("1. 這次（2026/12）的進度", "h2"))
st.append(tbl([["事件日", "日期", "說明"],
               ["第 0 天", "12/15（二）", "基準收盤"],
               ["第 1 天", "12/16（三）", "持股檔數 40 → 48，基金開始調整"],
               [f"第 {live_day} 天", "12/23（三）", f"大量納入股累積 {f(live_add.iloc[-1])}，大量剔除股 {f(liveD)}，0050 {f(live_m)}"],
               ["第 7 天", "12/24（四）", "今天"],
               ["第 8 天", "12/28（一）", "預計最後一天（12/25 休市）；2025/5 那期調整了 10 天，可能會延後"]],
              [24 * mm, 30 * mm, 120 * mm], hl_rows=(4,), num_from=9))
st.append(Spacer(1, 4))
x2 = L[L.類別.isin(["納入", "剔除"])].sort_values(["類別", "k"], ascending=[True, False])
rows = [["代號", "名稱", "類別", "預估調整張數", "20 日均量", "調整量/均量（倍）", "第 0 天至今"]]
for _, r in x2.iterrows():
    rows.append([r.代號, r.名稱, r.類別, f"{int(r.調整張數):,}", f"{int(r.均量張數):,}", f"{r.k:.1f}", f(r["至今%"])])
st.append(tbl(rows, [18 * mm, 24 * mm, 18 * mm, 30 * mm, 26 * mm, 30 * mm, 28 * mm], num_from=3))
st.append(p("名單來自 00919 實際持股的變化。納入股的調整張數是依目前已完成的天數，外推成 8 天的總量；剔除股用調整前的持股張數。"
            "「至今」是第 0 天收盤到 12/23 收盤的漲跌。剔除股這期也跟著大盤漲，瑞昱 +36%。", "cap"))

st.append(PageBreak())
st.append(p("2. 歷史樣態：逐日走勢", "h2"))
st.append(Image(SP + "/g1.png", width=174 * mm, height=85 * mm))
st.append(p("完成的三期平均，不含進行中的 2026/12。灰底是調整期間。", "cap"))
cols = [-5, -2, 0, 1, 2, 4, 6, 8, 10, 15]
nm = {-5: "前5天", -2: "前2天", 0: "第0天", 15: "第15天"}
rows = [["組別"] + [nm.get(c, f"第{c}天") for c in cols]]
for g in [GA, GB, DA, DB, "0050"]:
    rows.append([g] + [f"{(round(avg.loc[g, c], 1) + 0.0):+.1f}" for c in cols])
st.append(tbl(rows, [24 * mm] + [15 * mm] * 10, hl_rows=(1,)))
st.append(Spacer(1, 4))
st += bl(["<b>基金買得很平均</b>：2025/12、2026/6、2026/12 每天大約買 1/8（12～14%）。2025/5 前幾天比較慢，分 10 天做完。",
          "<b>大量納入股的漲幅集中在第 1～4 天</b>，平均第 1 天就 +2.8%，第 4 天 +4.2%，之後走平，到結束日約 +4.9%。但這個平均幾乎都是 2026/6 那期貢獻的。",
          "<b>提前進場沒有好處</b>：2025/5 大量納入股在調整前 5 天就先漲了 3%，等到調整開始反而一路跌，表示價格提早反映了；2026/6 則是調整前一路跌、調整開始才大漲。",
          "<b>大量剔除股前半段小跌，調整後段反彈</b>：例如 2025/5 第 8 天單日就反彈了 5%，調整結束後才又跌回來。"])
st.append(Spacer(1, 3))
st.append(Image(SP + "/g2.png", width=174 * mm, height=57 * mm))
st.append(p("各期分開看。2026/6 和 2026/12 大量納入股都明顯跑贏 0050；2025/5、2025/12 則持平甚至略輸。", "cap"))

st.append(PageBreak())
st.append(p("3. 進出場時點比較", "h2"))
st.append(p("做多大量納入股（≧4 倍），等權重，未扣成本。出場以「結束日」為準（2025/5 結束日是第 10 天，其他兩期是第 8 天）。", "b"))
combos = [("第0天", 0, False, "結束日", 0), ("前1天", -1, False, "結束日", 0), ("前2天", -2, False, "結束日", 0), ("前5天", -5, False, "結束日", 0),
          ("第0天", 0, False, "結束前1天", -1), ("第0天", 0, False, "結束前4天", -4), ("第6天", 6, False, "結束日", 0), ("結束日", 0, True, "結束後5天", 5)]
rows = [["進場", "出場"] + DONE + ["平均", "最差"]]
for an, a, ae, bn, b in combos:
    v = [seg(t, GA, a, b, a_end=ae) for t in DONE]
    rows.append([an, bn] + [f(z) for z in v] + [f(np.nanmean(v)), f(np.nanmin(v))])
st.append(tbl(rows, [20 * mm, 24 * mm, 24 * mm, 24 * mm, 24 * mm, 29 * mm, 29 * mm], hl_rows=(1,), num_from=2))
st.append(p("在所有進出場組合裡，最差一期最好的是「第 0 天進、結束前 4 天出」，但最差那期也是 -1.0%，<b>沒有任何組合三期都賺</b>。"
            "提前進場雖然平均報酬比較高，但全是 2026/6 那期撐起來的，2025 年兩期反而賠更多。", "cap"))
st.append(Spacer(1, 6))
st.append(p("放空大量剔除股（≧4 倍）：", "b"))
rows = [["進場", "出場"] + DONE + ["平均"]]
for an, a, ae, bn, b in [("第0天", 0, False, "結束前4天", -4), ("第0天", 0, False, "結束前3天", -3), ("第0天", 0, False, "結束日", 0), ("結束日", 0, True, "結束後5天", 5)]:
    v = [seg(t, DA, a, b, a_end=ae, sgn=-1) for t in DONE]; rows.append([an, bn] + [f(z) for z in v] + [f(np.nanmean(v))])
st.append(tbl(rows, [20 * mm, 24 * mm, 28 * mm, 28 * mm, 28 * mm, 30 * mm], num_from=2))
st.append(p("正數代表放空賺錢。只在前半段穩定小賺；抱到結束日，2025/5 會賠 6.3%。這一期的剔除股跟著大盤漲，到第 6 天已經 "
            f"{f(liveD)}，放空會虧。", "cap"))
st.append(Spacer(1, 6))
st.append(p("避險方式比較（100 萬本金，第 0 天進、結束日出，單位萬元）：", "b"))
h = H[(H.進 == 0) & (H.出 == 0)]
rows = [["期別", "0050 同期", "beta", "A 全做多", "B 50 萬多 + 50 萬空剔除≧4倍", "C 50 萬多 + 50 萬空全部剔除", "D 全做多 + 空台指（名目 = beta × 100 萬）"]]
for _, r in h.iterrows():
    rows.append([r.期別, f(r.m0050), f"{r.beta:.2f}", f"{r.A:+.1f}", f"{r.B:+.1f}", f"{r.C:+.1f}", f"{r.D:+.1f}"])
st.append(tbl(rows, [18 * mm, 18 * mm, 16 * mm, 20 * mm, 32 * mm, 32 * mm, 38 * mm], num_from=1))
st.append(p("2025/5 那期大盤漲 5%、納入股卻小跌，所以不管用哪種方式避險都會擴大虧損。2026/6 那期大盤跌 5%，用台指避險的 D 最好（+18.9）。"
            "放空剔除股的 B、C 會讓資金砍半，獲利也跟著減少。", "cap"))

st.append(Spacer(1, 6))
st.append(p("4. 限制與方法", "h2"))
st += bl(["<b>樣本很少</b>：完成的只有 3 期，而且結果兩極（兩期小賠、一期 +17.6%），平均數會被那一期主導。",
          "<b>調整天數不一樣</b>：2025/5 那期是 10 天，其他兩期是 8 天，所以出場時點用「相對結束日」來比較。",
          "<b>報酬是原始報酬</b>，沒有扣大盤；成本來回約 0.6%（手續費＋證交稅）沒有扣。",
          "<b>倍數用的是實際持股</b>：完成的三期用真實的調整量；進行中那期是用已完成天數外推。",
          "<b>方法</b>：第 1 天 = 持股檔數增加的那天；結束日 = 檔數回落的前一天；均量 = 第 0 天往前 20 個交易日的平均成交張數；各組報酬是組內等權平均。"])

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=14 * mm, title="00919 換股調整期間回測報告")
def foot(c, d):
    c.setFont("JH", 7); c.setFillColor(colors.HexColor(MUTED)); c.drawRightString(192 * mm, 8 * mm, f"第 {d.page} 頁"); c.drawString(18 * mm, 8 * mm, "僅供研究參考，非投資建議")
doc.build(st, onFirstPage=foot, onLaterPages=foot)
print(OUT)
