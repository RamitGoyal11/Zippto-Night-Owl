"""Zippto Night Owl dashboard. Run: streamlit run app.py"""
from pathlib import Path
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / "data"
STORE_NIGHT_COST = 2300.0
st.set_page_config(page_title="Zippto Night Owl", layout="wide")


@st.cache_data
def load():
    o = pd.read_csv(DATA / "orders_clean.csv.gz")
    # Night store cost is shared by the orders of that store on that night, so margin stays
    # correct under any filter. (In this data every night store-night has at least one order.)
    night = o.is_night == 1
    per_store_night = o[night].groupby(["store_id", "order_date"])["order_id"].transform("size")
    o["store_cost"] = 0.0
    o.loc[night, "store_cost"] = STORE_NIGHT_COST / per_store_night
    o["margin"] = o.net_revenue - o.rider_cost - o.packaging_cost - o.store_cost
    return o


def metrics(df):
    n = len(df)
    per_customer = df.groupby("customer_id").size()
    return {
        "Orders": n,
        "GMV": df.gmv.sum(),
        "AOV": df.gmv.mean() if n else 0,
        "Margin / order": df.margin.mean() if n else 0,
        "Repeat rate %": 100 * (per_customer >= 2).mean() if n else 0,
        "On-time %": 100 * df.on_time.mean() if n else 0,
    }


def table(df, by):
    rows = [{by: key, **metrics(g)} for key, g in df.groupby(by)]
    return pd.DataFrame(rows).set_index(by).round(2)


o = load()
st.title("Zippto Night Owl")
st.caption("Cleaned, delivered orders. Night = 00:00-04:00 IST. Night delivery launched 28 Sep 2026. "
           "Margin = 22% of (GMV - discount) + delivery fee - rider - packaging - night store cost.")

with st.sidebar:
    st.header("Filters")
    city = st.multiselect("City", sorted(o.city.unique()), help="Empty = all")
    band = st.multiselect("Hour band (IST)", sorted(o.hour_band.unique()), help="00-04 is night")
    weeks = sorted(o.week_start.unique())
    w0, w1 = st.select_slider("Weeks (Monday start)", options=weeks, value=("2026-09-28", weeks[-1]))
    group = st.multiselect("Experiment group", ["free_delivery", "control"], help="Assigned at launch")

f = o[(o.week_start >= w0) & (o.week_start <= w1)]
if city:
    f = f[f.city.isin(city)]
if band:
    f = f[f.hour_band.isin(band)]
if group:
    f = f[f.experiment_group.isin(group)]
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()

m = metrics(f)
cols = st.columns(6)
formats = {"Orders": "{:,.0f}", "GMV": "Rs {:,.0f}", "AOV": "Rs {:,.2f}", "Margin / order": "Rs {:,.2f}",
           "Repeat rate %": "{:.1f}%", "On-time %": "{:.1f}%"}
for c, (k, v) in zip(cols, m.items()):
    c.metric(k.replace(" %", ""), formats[k].format(v))
st.caption("Repeat rate = share of customers in the current selection with 2 or more orders in it.")

trend_tab, drill_tab, exp_tab, econ_tab = st.tabs(["Weekly trends", "Drill-down", "Experiment", "Margin build-up"])

with trend_tab:
    wk = f.assign(period=f.is_night.map({1: "Night", 0: "Day"}))
    measure = st.selectbox("Measure", ["Orders", "GMV", "AOV", "Margin / order", "Repeat rate %", "On-time %"], index=3)
    rows = [{"week": w, "period": p, measure: metrics(g)[measure]} for (w, p), g in wk.groupby(["week_start", "period"])]
    st.line_chart(pd.DataFrame(rows).pivot(index="week", columns="period", values=measure))

with drill_tab:
    st.subheader("1. By city")
    st.dataframe(table(f, "city"), width="stretch")
    c1 = st.selectbox("Open a city", sorted(f.city.unique()))
    fc = f[f.city == c1]
    st.subheader(f"2. Stores in {c1}")
    st.dataframe(table(fc, "store_id"), width="stretch")
    s1 = st.selectbox("Open a store", sorted(fc.store_id.unique()))
    fs = fc[fc.store_id == s1]
    st.subheader(f"3. Days for {s1}")
    st.dataframe(table(fs, "order_date"), width="stretch")
    d1 = st.selectbox("Open a day", sorted(fs.order_date.unique(), reverse=True))
    st.subheader(f"4. Orders, {s1} on {d1}")
    show = ["order_id", "ts_ist", "customer_id", "experiment_group", "gmv", "discount", "delivery_fee",
            "refund_amt", "rider_cost", "packaging_cost", "store_cost", "margin", "on_time"]
    st.dataframe(fs[fs.order_date == d1][show].sort_values("ts_ist").round(2), hide_index=True, width="stretch")

with exp_tab:
    st.write("Night orders per assigned user, by week since launch. Uses all users; the sidebar filters do not apply.")
    users = pd.read_csv(DATA / "users.csv.gz").experiment_group.value_counts()
    n = o[(o.is_night == 1) & (o.since_launch == 1)]
    weekly = n.groupby(["week_start", "experiment_group"]).size().unstack() / users
    st.line_chart(weekly)
    lift = (100 * (weekly.free_delivery / weekly.control - 1)).rename("lift %")
    st.bar_chart(lift)
    st.write("The lift from free delivery fades to about zero by week 8.")

with econ_tab:
    st.write("Contribution per order for the current selection (Rs).")
    parts = {"Goods margin (22%)": 0.22 * (f.gmv - f.discount).mean(), "Delivery fee": f.delivery_fee.mean(),
             "Rider": -f.rider_cost.mean(), "Packaging": -f.packaging_cost.mean(),
             "Night store": -f.store_cost.mean()}
    parts["Contribution margin"] = sum(parts.values())
    st.dataframe(pd.DataFrame({"Rs per order": parts}).round(2), width="stretch")
    st.write("Margin per order by hour band and city")
    st.dataframe(f.pivot_table(index="hour_band", columns="city", values="margin", aggfunc="mean").round(2), width="stretch")
    st.caption(f"Refunds in this selection: Rs {f.refund_amt.sum():,.0f}. They are not deducted here, "
               "following the cost sheet; the report shows the effect.")
