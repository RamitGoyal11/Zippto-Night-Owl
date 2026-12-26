"""Night economics scenarios and a 4-week night demand forecast. Run after build.py."""
from pathlib import Path
import warnings
import numpy as np, pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing
warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
o = pd.read_csv(ROOT / "data/orders_clean.csv.gz", parse_dates=["order_date"])
u = pd.read_csv(ROOT / "data/users.csv.gz")
night = o[(o.since_launch == 1) & (o.is_night == 1)].copy()
night["cm_var"] = night.net_revenue - night.rider_cost - night.packaging_cost
STORE_NIGHT, NIGHTS = 2300, 56

# Scenarios over the same 8 weeks. "Everyone pays" scales the control group to all users.
rows = []
users = u.groupby(["city", "experiment_group"]).size()
for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad", "All"]:
    n = night if city == "All" else night[night.city == city]
    all_users = len(u) if city == "All" else (u.city == city).sum()
    stores = 16 if city == "All" else 4
    def row(name, orders, cm_var_per_order, n_stores):
        total = orders * cm_var_per_order - n_stores * NIGHTS * STORE_NIGHT
        rows.append((city, name, round(orders), n_stores, total / orders, total, 
                     n_stores * STORE_NIGHT * NIGHTS / cm_var_per_order / (n_stores * NIGHTS), orders / (n_stores * NIGHTS)))
    row("1 Actual (half the users get free delivery)", len(n), n.cm_var.mean(), stores)
    for grp, label in [("control", "2 Everyone pays the Rs 25 night fee"), ("free_delivery", "4 Everyone gets free delivery")]:
        g = n[n.experiment_group == grp]
        gu = (u.experiment_group == grp) & ((u.city == city) | (city == "All"))
        orders = len(g) / gu.sum() * all_users
        row(label, orders, g.cm_var.mean(), stores)
        if grp == "control":
            row("3 Fee + 2 night stores per city (assumes all demand is kept)", orders, g.cm_var.mean(), stores // 2)
sc = pd.DataFrame(rows, columns=["city", "scenario", "night_orders", "night_stores", "cm_per_order", "total_cm",
                                 "breakeven_orders_per_store_night", "actual_orders_per_store_night"]).sort_values(["city", "scenario"])
sc.to_csv(R / "scenarios.csv", index=False)
print(sc.round(1).to_string(index=False))

# Forecast: damped-trend Holt-Winters with a weekly cycle, per city.
daily = night.groupby(["order_date", "city"]).size().unstack().asfreq("D").fillna(0)
def fit(s, h):
    return ExponentialSmoothing(s, trend="add", damped_trend=True, seasonal="add", seasonal_periods=7,
                                initialization_method="estimated").fit().forecast(h)
train, test = daily.sum(axis=1)[:-14], daily.sum(axis=1)[-14:]
hw = fit(train, 14); naive = np.tile(train[-7:].values, 2)
bt = pd.DataFrame({"model": ["Holt-Winters (damped)", "Repeat last week"],
                   "mape_pct": [100 * np.mean(np.abs(hw.values - test.values) / test.values),
                                100 * np.mean(np.abs(naive - test.values) / test.values)]})
bt.to_csv(R / "forecast_backtest.csv", index=False)
fc = pd.DataFrame({c: fit(daily[c], 28) for c in daily.columns})
fc["total"] = fc.sum(axis=1)
resid_sd = np.std(test.values - hw.values, ddof=1)
fc["low_80"], fc["high_80"] = fc.total - 1.28 * resid_sd, fc.total + 1.28 * resid_sd
fc.index.name = "date"
fc.round(1).to_csv(R / "forecast_daily.csv")
daily.assign(total=daily.sum(axis=1)).to_csv(R / "night_daily_actual.csv")
print(bt.round(2).to_string(index=False))
w = fc.resample("7D").sum()[["Bengaluru", "Mumbai", "Gurugram", "Hyderabad", "total"]].round()
w.to_csv(R / "forecast_weekly.csv"); print(w)
print("last 4 actual weeks", daily.sum(axis=1).resample("7D").sum().tail(4).tolist())
print("weekday mean", daily.sum(axis=1).groupby(daily.index.day_name()).mean())
