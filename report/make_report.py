"""Builds Zippto_Night_Owl_Report.pdf from results/. Run after build.py and the analysis scripts."""
import re
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image,
                                XPreformatted, KeepTogether)

ROOT = Path(__file__).resolve().parent.parent
R, OUT = ROOT / "results", ROOT / "report"
csv = lambda n: pd.read_csv(R / f"{n}.csv")
BLUE, AQUA, INK, GRID = "#2a78d6", "#1baf7a", "#333333", "#dddddd"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999",
                     "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True, "text.color": INK})

def save(name, w=170, h=62):
    plt.gcf().set_size_inches(w / 25.4, h / 25.4); plt.tight_layout()
    plt.savefig(OUT / name, dpi=200); plt.close()
    return Image(str(OUT / name), w * mm, h * mm)

ss = getSampleStyleSheet()
B = ParagraphStyle("b", parent=ss["Normal"], fontSize=10.5, leading=13.6, spaceAfter=5)
H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=15, leading=19, spaceBefore=0, spaceAfter=7)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, leading=15, spaceBefore=7, spaceAfter=4)
S = ParagraphStyle("s", parent=B, fontSize=8.5, leading=10.5, spaceAfter=0)
CODE = ParagraphStyle("c", fontName="Courier", fontSize=6.8, leading=8.2)
P = lambda t, s=B: Paragraph(t, s)
bullets = lambda items: [Paragraph(t, B, bulletText="•") for t in items]

def table(rows, widths, head=True):
    data = [[c if not isinstance(c, str) else Paragraph(c, S) for c in r] for r in rows]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if head else 0)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef3fa"))]))
    return t

story = []
# ---------------- 1. CFO memo ----------------
story += [P("CFO memo: should Zippto keep delivering at night?", H1),
  P("To: CFO, Zippto &nbsp;&nbsp; Data: 28 Sep to 22 Nov 2026 (8 weeks since launch), 4 cities", S), Spacer(1, 6),
  P("Decision", H2),
  P("<b>Do not keep night delivery as it runs today.</b> (1) End free night delivery and charge everyone the Rs 25 fee. "
    "(2) Keep nights in Bengaluru and Mumbai and test serving each city from 2 night stores instead of 4. "
    "(3) Run the same test in Gurugram and Hyderabad with a strict exit: stop nights there unless margin per night order "
    "is zero or better after 4 weeks."),
  P("Three pieces of evidence", H2),
  P("<b>1. Nights lose money, and only nights.</b> Each night order loses Rs 21.52 after rider, packaging and store cost; "
    "each day order earns Rs 97.17. That is a Rs 6.3 lakh loss on 29,343 night orders in 8 weeks. Night stores cost "
    "Rs 2,300 per store per night, about Rs 70 per order at current volume."),
  P("<b>2. Free delivery buys a fading bump at a loss.</b> It brought no extra night customers (21.5% vs 21.2%). Night orders "
    "per user rose 14.9% over 8 weeks, but the lift fell from 37% in week 1 to 0% in week 8. Total margin per user fell "
    "Rs 7.47 (95% CI Rs 1.16 to 13.77)."),
  P("<b>3. We see no habit spilling into the day.</b> Free-delivery users placed about the same number of day orders as "
    "control (+1.0%, 95% CI -0.8% to +2.7%). Customers who ordered at night did not raise their day ordering compared with "
    "those who did not."),
  P("What each option would have earned over the same 8 weeks", H2)]
sc = csv("scenarios")
names = {"1": "As run (half get free delivery)", "2": "Everyone pays the fee, 16 night stores",
         "3": "Fee + 8 night stores (all demand kept)", "4": "Free for everyone"}
rows = [["Margin per night order (Rs)", "All", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]]
for k, v in names.items():
    x = sc[sc.scenario.str.startswith(k)].set_index("city").cm_per_order
    rows.append([v] + [f"{x[c]:+.1f}" for c in ["All", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]])
story += [table(rows, [62, 20, 22, 20, 22, 22]), Spacer(1, 6), P("Risks", H2)]
def retention(city):
    x = sc[(sc.city == city) & sc.scenario.str.startswith("3")].iloc[0]
    cost = x.night_stores * 56 * 2300
    return 100 * cost / (x.total_cm + cost)
story += bullets([
  f"<b>The 8-store option is untested.</b> It assumes no lost orders. To break even it must keep {retention('All'):.0f}% of demand "
  f"overall, but {retention('Gurugram'):.0f}% in Gurugram and {retention('Hyderabad'):.0f}% in Hyderabad. Longer rides may also hurt on-time delivery.",
  "<b>Removing the waiver may annoy its users.</b> They could order less than the control group did. Watch them weekly.",
  "<b>The true loss is probably larger.</b> The cost sheet ignores refunds; deducting them in full takes night margin to "
  "about -Rs 34 per order.",
  "<b>Eight weeks is short.</b> A slower habit effect cannot be ruled out. The experiment tested the fee, not night "
  "delivery itself."])
story.append(PageBreak())

# ---------------- 2. Data quality ----------------
d = csv("data_quality").set_index("check")["count"]; n = lambda k: f"{d[k]:,}"
story += [P("M1. Data quality", H1),
 table([["Issue", "Rows affected", "Fix"],
  ["Duplicate order rows (same order_id). Only " + n("exact_duplicate_rows") + " are exact copies; the rest differ in city spelling or timestamp format", n("duplicate_rows"),
   "Standardise city and time first, then keep one row per order_id (app copy). A plain DISTINCT on raw rows would miss most of them"],
  ["City written 13 ways (BLR, Bombay, Gurgaon, trailing spaces...)", n("city_variant_rows"), "Mapped to 4 cities; checked against each customer's home city (0 mismatches)"],
  ["Two clocks: legacy_pos stamps UTC, app stamps IST", n("utc_rows"), "Added 5h30 to UTC rows. " + n("night_flag_changed_by_tz") + " raw rows would otherwise be on the wrong side of the midnight-4 AM window"],
  ["Refunds stored as separate negative rows, stamped 6 hours after the order", n("refund_rows_raw") + " (" + n("refunded_orders") + " unique)",
   "Joined to the parent order, so a night order's refund stays a night refund"],
  ["Test orders (customer C_TEST_QA, GMV Re 1)", n("test_rows_raw") + " (" + n("test_rows_after_dedup") + " unique)", "Removed"],
  ["Cancelled orders", n("cancelled_after_dedup") + " unique", "Excluded from delivered orders"]], [68, 28, 74]),
 Spacer(1, 8), P("Counts before and after", H2),
 table([["Step", "Rows"], ["Raw rows", n("raw_rows")], ["After de-duplication", n("after_dedup")],
        ["Less unique test rows", n("test_rows_after_dedup")], ["Less refund rows (moved to a column)", n("refund_rows_after_dedup")],
        ["Less cancelled orders", n("cancelled_after_dedup")], ["<b>Clean delivered orders</b>", "<b>" + n("clean_delivered") + "</b>"]], [90, 35])]

# ---------------- 3. Unit economics ----------------
m = csv("margin_by_band_city")
g = m.assign(night=m.hour_band == "00-04").groupby("night")[["orders","gmv","discount","goods_margin","delivery_fee","net_revenue","rider","packaging","store"]].sum()
per = g.div(g.orders, axis=0)
rows = [["Rs per order, since launch", "Night", "Day"]]
for col, lab, sign in [("gmv","GMV",1),("discount","Discount",-1),("goods_margin","22% margin on (GMV - discount)",1),("delivery_fee","Delivery fee",1),
                       ("net_revenue","Net revenue",1),("rider","Rider",-1),("packaging","Packaging",-1),("store","Night store",-1)]:
    rows.append([lab, f"{sign*per.loc[True,col]+0:,.2f}", f"{sign*per.loc[False,col]+0:,.2f}"])
rows.append(["<b>Contribution margin</b>", "<b>-21.52</b>", "<b>97.17</b>"])
pv = m.pivot(index="hour_band", columns="city", values="cm_per_order")
rows2 = [["Hour band (IST)"] + list(pv.columns)] + [[i] + [f"{v:,.2f}" for v in r] for i, r in pv.iterrows()]
story += [PageBreak(), P("M2. Unit economics", H1), P("<b>Night orders are not margin-positive.</b> Before store cost they earn about Rs 48, "
          "but the store cost of about Rs 70 per order turns this into a loss. All 896 store-nights had at least one order, "
          "and all are charged."), table(rows, [80, 30, 30]), Spacer(1, 8), P("Contribution margin per order by hour band and city (Rs)", H2),
          table(rows2, [34, 30, 30, 30, 30]), Spacer(1, 8),
          P("Refunds are not in the cost sheet's net revenue, so the headline excludes them. Sensitivity for night / day margin per order: "
            "losing 22% margin on refunded GMV gives -24.36 / 94.88; losing the full refunded amount gives -34.44 / 86.76.")]

# ---------------- 4. 12 answers ----------------
ans = ["316,981 delivered orders",
 "1. Bengaluru Rs 3,21,23,772<br/>2. Mumbai Rs 2,91,64,027<br/>3. Gurugram Rs 1,70,17,373<br/>4. Hyderabad Rs 1,68,15,853",
 "16.89%", "Night Rs 475.08<br/>Day Rs 575.30",
 "Night 80.31%<br/>Day 66.58%<br/>(night promise is 15 min, day 10 min)",
 "Night -Rs 21.52<br/>Day Rs 97.17", "Hyderabad, -Rs 52.14", "85.72% (7,687 of 8,968)", "Night 2.72%<br/>Day 1.81%", "3,702", "102,224",
 "Free 0.7467<br/>Control 0.6501<br/>Lift 14.85%"]
text = (R / "answers.md").read_text()
sqls = re.findall(r"```sql\n(.*?)\n```", text, re.S)
qs = ["Delivered orders after cleaning", "Net GMV by city, ranked", "Night share of orders", "AOV night / day", "On-time %",
      "Contribution margin per order", "Most negative city per night order", "Night repeat rate", "Refund rate",
      "Duplicate rows removed", "Raw rows in UTC", "Experiment: night orders per user"]
rows = [["Question and answer", "Query (SQLite; tables built by sql/01_clean.sql)"]]
for i, (q, a, s) in enumerate(zip(qs, ans, sqls), 1):
    rows.append([Paragraph(f"<b>Q{i}. {q}</b><br/>{a}", S), XPreformatted("\n".join(
        l if len(l) <= 90 else __import__("textwrap").fill(l, 90, subsequent_indent="    ") for l in s.split("\n")).replace("&","&amp;").replace("<","&lt;"), CODE)])
story += [PageBreak(), P("M3. The 12 business questions", H1), table(rows, [46, 134])]

# ---------------- 5. Experiment ----------------
bal, eff, wk, nov, cu = map(csv, ["exp_balance","exp_effects","exp_weekly","exp_novelty_test","exp_cuped"])
def num(v): return f"{v:,.4f}" if abs(v) < 2 else f"{v:,.2f}"
def pval(p): return "&lt;0.001" if p < 0.001 else f"{p:.3f}"
rows = [["Metric", "Free", "Control", "Difference (95% CI)", "p"]]
for r in eff.itertuples():
    rows.append([r.metric, num(r.free_delivery), num(r.control), f"{num(r.diff)} ({num(r.ci_low)} to {num(r.ci_high)})", pval(r.p_value)])
br = [["Check", "Free", "Control", "Std. diff", "p"]]
for r in bal.itertuples():
    br.append([r.metric, num(r.free_delivery), num(r.control), "" if pd.isna(r.std_mean_diff) else f"{r.std_mean_diff:.3f}", pval(r.p_value)])
plt.fill_between(wk.week, wk.ci_low, wk.ci_high, color=BLUE, alpha=.15, lw=0)
plt.plot(wk.week, wk.lift_pct, color=BLUE, lw=2, marker="o"); plt.axhline(0, color="#888888", lw=1)
plt.xlabel("Week since launch"); plt.ylabel("Lift in night orders per user (%)")
story += [PageBreak(), P("M4. Experiment: free night delivery vs control", H1),
  P("Method: intention to treat, one row per assigned user (21,098 free, 20,902 control), all 8 weeks. Per-order metrics use the "
    "delta method because users, not orders, were randomised. Margins here are before the fixed store cost, which a fee waiver does not change."),
  P("Randomisation", H2), table(br, [70, 28, 28, 24, 20]), Spacer(1, 4),
  P("The split and pre-launch behaviour are balanced (no pre-launch night orders exist, so day behaviour is compared). Signup age "
    "differs by about 3 days (p = 0.009); the standardised gap of 0.026 is too small to matter, and adjusting for pre-launch orders "
    "leaves results essentially unchanged."),
  P("Effects", H2), table(rows, [68, 19, 19, 48, 16]), Spacer(1, 4),
  P("Adjusted for pre-launch orders (CUPED): " + "; ".join(f"{r.metric[0].lower() + r.metric[1:]} {r.adjusted_diff:+.3f} ({r.ci_low:+.3f} to {r.ci_high:+.3f})" for r in cu.itertuples()) + "."),
  KeepTogether([P("Novelty effect", H2), save("lift.png"),
  P(f"The lift fades. The gap in night orders per user shrinks by {abs(nov.estimate[0]):.4f} each week "
    f"(95% CI {abs(nov.ci_high[0]):.4f} to {abs(nov.ci_low[0]):.4f}, p &lt; 0.001). By week 8 it is -0.03% (CI -7.2% to +7.7%). "
    "The 8-week average of 14.9% overstates what a permanent waiver would deliver.")]),
  P("Could this result be wrong?", H2)] + bullets([
  "Both groups share stores and riders, so extra free-group orders could affect the control group's delivery times.",
  "Customers may have learned that others get free delivery and changed behaviour.",
  "Several metrics were tested; the small total-margin loss (p = 0.020) is weaker evidence than the per-order cost or the frequency lift.",
  "Week 7 and 8 intervals include zero; a longer run is needed to tell whether the lift is gone or only small."])

# ---------------- 6. Dashboard + bonus ----------------
did, dt, bt, fw = map(csv, ["habit_did","habit_did_test","forecast_backtest","forecast_weekly"])
act = pd.read_csv(R/"night_daily_actual.csv", parse_dates=["order_date"]); fc = pd.read_csv(R/"forecast_daily.csv", parse_dates=["date"])
plt.plot(act.order_date, act.total, color=BLUE, lw=1.5, label="Actual"); plt.plot(fc.date, fc.total, color=AQUA, lw=2, label="Forecast")
plt.fill_between(fc.date, fc.low_80, fc.high_80, color=AQUA, alpha=.18, lw=0, label="80% range (approx.)")
plt.ylim(0); plt.ylabel("Night orders per day"); plt.legend(frameon=False, ncol=3, loc="lower left")
import matplotlib.dates as md; plt.gca().xaxis.set_major_formatter(md.DateFormatter("%d %b"))
story += [PageBreak(), P("M5. Dashboard", H1),
  P("A Streamlit app (app.py) shows orders, GMV, AOV, margin per order, repeat rate and on-time %, filtered by city, hour band, week "
    "and experiment group. It drills down from city to store to day to order, and has weekly trend, experiment and margin build-up views."),
  P("Bonus: do night users order more in the day?", H2),
  table([["Customers", "Count", "Day orders/week before", "Day orders/week after"]] + [[r.segment, f"{r.users:,}", f"{r.day_orders_per_week_pre:.4f}", f"{r.day_orders_per_week_post:.4f}"] for r in did.itertuples()], [45, 25, 45, 45]),
  Spacer(1, 4),
  P(f"No. Difference-in-differences: {dt.did_day_orders_per_week[0]:+.4f} day orders per week (95% CI {dt.ci_low[0]:+.4f} to {dt.ci_high[0]:+.4f}). "
    "Night users chose themselves, so this is descriptive. The randomised comparison (day orders, free vs control) also shows no clear effect."),
  P("Bonus: 4-week night demand forecast", H2), save("forecast.png"),
  P(f"Damped-trend Holt-Winters with a weekly cycle, per city. On a 14-day holdout its error (MAPE) is {bt.mape_pct[0]:.1f}%, against "
    f"{bt.mape_pct[1]:.1f}% for repeating the last week. It assumes the current fee mix and no holidays; changing either breaks it."),
  table([["Week starting", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad", "Total"]] + [[str(r.date)[:10]] + [f"{v:,.0f}" for v in (r.Bengaluru, r.Mumbai, r.Gurugram, r.Hyderabad, r.total)] for r in fw.itertuples()], [34, 25, 25, 25, 25, 22])]

# ---------------- 7. AI judgment ----------------
story += [PageBreak(), P("M7. AI judgment", H1), P("Where AI helped", H2),
  P("An AI assistant (Claude) profiled the data, wrote the cleaning and question SQL, the experiment and forecast code, the dashboard and the draft of this report."),
  P("How the output was checked", H2)] + bullets([
  "All 12 answers were recomputed by a separate pandas script (analysis/verify.py) that reads the raw files and reuses none of the SQL. They agree. Both were written by the same AI, so this catches coding slips, not a shared wrong definition.",
  "Cleaning was tested against expectations: after standardising, duplicate copies are identical; every refund has a delivered parent; order cities match customer cities.",
  "Converted UTC rows show the same hour-of-day shape as app rows."]) + [
  P("One place it was wrong", H2),
  P("An early AI check compared order city with customer home city using the first three letters. It reported 37,083 mismatches, because "
    "'Bombay' does not start like 'Mumbai' (nor 'BLR' like 'Bengaluru'). Re-running with the full city mapping gave 0. Acting on the first number would have "
    "invented a data problem."),
  P("Assumptions to challenge", H2)] + bullets([
  "Store cost is charged to all 16 night stores for all 56 nights and treated as fixed.",
  "Night and day on-time rates are measured against different promises (15 and 10 minutes), so they are not like for like.",
  "Night share, AOV and margin include both experiment groups, so they reflect half of users paying no night fee."])

def footer(c, doc):
    c.setFont("Helvetica", 8); c.drawRightString(A4[0] - 15 * mm, 9 * mm, str(doc.page))
SimpleDocTemplate(str(OUT / "Zippto_Night_Owl_Report.pdf"), pagesize=A4, leftMargin=15*mm, rightMargin=15*mm, topMargin=14*mm, bottomMargin=15*mm,
                  title="Zippto Night Owl report").build(story, onFirstPage=footer, onLaterPages=footer)
