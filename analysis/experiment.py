"""Free delivery vs control: randomisation checks, effects with 95% CIs, novelty, day-order halo.
Run after build.py. Writes results/exp_*.csv"""
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
import statsmodels.formula.api as smf

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"
o = pd.read_csv(ROOT / "data/orders_clean.csv.gz", parse_dates=["ts_ist", "order_date", "week_start"])
u = pd.read_csv(ROOT / "data/users.csv.gz", parse_dates=["signup_date"]).set_index("customer_id")
# margin before the fixed store cost (a fee waiver does not change how many stores are open)
o["cm_var"] = o.net_revenue - o.rider_cost - o.packaging_cost
o["refund_full"] = o.refund_amt
pre, post = o[o.since_launch == 0], o[o.since_launch == 1]
night, day = post[post.is_night == 1], post[post.is_night == 0]

def per_user(df, name, col=None):
    g = df.groupby("customer_id")
    u[name] = (g.size() if col is None else g[col].sum())
    u[name] = u[name].fillna(0)

per_user(pre, "pre_orders"); per_user(pre, "pre_gmv", "gmv"); per_user(pre, "pre_cm", "cm_var")
per_user(night, "n_orders"); per_user(night, "n_gmv", "gmv"); per_user(night, "n_cm", "cm_var")
per_user(night, "n_refund", "refund_amt")
per_user(day, "d_orders"); per_user(day, "d_cm", "cm_var")
per_user(post, "all_orders"); per_user(post, "all_cm", "cm_var"); per_user(post, "all_refund", "refund_amt")
u["night_user"] = (u.n_orders > 0).astype(float)
u["all_cm_after_refunds"] = u.all_cm - u.all_refund
T, C = u[u.experiment_group == "free_delivery"], u[u.experiment_group == "control"]

# 1. randomisation
bal = []
srm_p = stats.chisquare([len(T), len(C)]).pvalue
bal.append(("Users (sample ratio test, 50/50)", len(T), len(C), np.nan, srm_p))
def smd(a, b): return (a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2)
u["signup_age_days"] = (pd.Timestamp("2026-09-28") - u.signup_date).dt.days
T, C = u[u.experiment_group == "free_delivery"], u[u.experiment_group == "control"]
for c, label in [("pre_orders", "Pre-launch orders per user"), ("pre_gmv", "Pre-launch GMV per user (Rs)"),
                 ("pre_cm", "Pre-launch margin per user (Rs)"), ("signup_age_days", "Days since signup")]:
    bal.append((label, T[c].mean(), C[c].mean(), smd(T[c], C[c]), stats.ttest_ind(T[c], C[c], equal_var=False).pvalue))
ct = pd.crosstab(u.city, u.experiment_group)
city_p = stats.chi2_contingency(ct).pvalue
for city in ct.index:
    bal.append((f"Share in {city}", (T.city == city).mean(), (C.city == city).mean(),
                smd((T.city == city).astype(float), (C.city == city).astype(float)), city_p))
pd.DataFrame(bal, columns=["metric", "free_delivery", "control", "std_mean_diff", "p_value"]).to_csv(R / "exp_balance.csv", index=False)

# 2. effects (intention to treat: every assigned user counts)
rows = []
def add(label, t, c, se, p=None):
    d = t - c; p = 2 * stats.norm.sf(abs(d / se)) if p is None else p
    rows.append((label, t, c, d, d - 1.96 * se, d + 1.96 * se, 100 * d / abs(c), p))
def mean_effect(label, col):
    a, b = T[col], C[col]
    add(label, a.mean(), b.mean(), np.sqrt(a.var() / len(a) + b.var() / len(b)))
def ratio_effect(label, num, den):
    # per-order metric with users as the randomisation unit (delta method)
    def rv(g):
        x, y = g[num], g[den]; r = x.sum() / y.sum()
        return r, np.var(x - r * y, ddof=1) / (len(g) * y.mean() ** 2)
    (a, va), (b, vb) = rv(T), rv(C)
    add(label, a, b, np.sqrt(va + vb))

mean_effect("Conversion: share of users with a night order", "night_user")
mean_effect("Frequency: night orders per assigned user", "n_orders")
ratio_effect("AOV of night orders (Rs)", "n_gmv", "n_orders")
ratio_effect("Night margin per night order, before store cost (Rs)", "n_cm", "n_orders")
mean_effect("Night margin per assigned user (Rs)", "n_cm")
mean_effect("Day orders per assigned user", "d_orders")
mean_effect("All orders per assigned user", "all_orders")
mean_effect("Total margin per assigned user, before store cost (Rs)", "all_cm")
mean_effect("Total margin per user after full refunds (Rs)", "all_cm_after_refunds")
eff = pd.DataFrame(rows, columns=["metric", "free_delivery", "control", "diff", "ci_low", "ci_high", "lift_pct", "p_value"])
eff.to_csv(R / "exp_effects.csv", index=False)

# 2b. same effects adjusted for pre-launch orders (CUPED), a precision and imbalance check
adj = []
theta_cols = {"n_orders": "Night orders per user", "d_orders": "Day orders per user", "all_cm": "Total margin per user (Rs)"}
for col, label in theta_cols.items():
    theta = np.cov(u[col], u.pre_orders)[0, 1] / u.pre_orders.var()
    y = u[col] - theta * (u.pre_orders - u.pre_orders.mean())
    a, b = y[u.experiment_group == "free_delivery"], y[u.experiment_group == "control"]
    d, se = a.mean() - b.mean(), np.sqrt(a.var() / len(a) + b.var() / len(b))
    adj.append((label, d, d - 1.96 * se, d + 1.96 * se, 2 * stats.norm.sf(abs(d / se))))
pd.DataFrame(adj, columns=["metric", "adjusted_diff", "ci_low", "ci_high", "p_value"]).to_csv(R / "exp_cuped.csv", index=False)

# 3. novelty: weekly lift since launch
size = u.experiment_group.value_counts()
night = night.copy(); night["week"] = (night.order_date - pd.Timestamp("2026-09-28")).dt.days // 7 + 1
wk = night.groupby(["customer_id", "week"]).size().unstack(fill_value=0).reindex(u.index, fill_value=0)
weekly = []
for w in wk.columns:
    a = wk.loc[u.experiment_group == "free_delivery", w]; b = wk.loc[u.experiment_group == "control", w]
    r = a.mean() / b.mean()
    se = np.sqrt(a.var() / (len(a) * a.mean() ** 2) + b.var() / (len(b) * b.mean() ** 2))
    weekly.append((w, a.sum(), b.sum(), a.mean(), b.mean(), 100 * (r - 1), 100 * (r * np.exp(-1.96 * se) - 1), 100 * (r * np.exp(1.96 * se) - 1)))
weekly = pd.DataFrame(weekly, columns=["week", "free_orders", "control_orders", "free_per_user", "control_per_user", "lift_pct", "ci_low", "ci_high"])
weekly.to_csv(R / "exp_weekly.csv", index=False)
# trend test: does the per-user difference shrink week by week? clustered by user
long = wk.stack().rename("orders").reset_index()
long["treat"] = (long.customer_id.map(u.experiment_group) == "free_delivery").astype(int)
m = smf.ols("orders ~ treat * week", long).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(long.customer_id)[0]})
ci = m.conf_int().loc["treat:week"]
pd.DataFrame([("difference in night orders per user, change per week", m.params["treat:week"], ci[0], ci[1], m.pvalues["treat:week"])],
             columns=["term", "estimate", "ci_low", "ci_high", "p_value"]).to_csv(R / "exp_novelty_test.csv", index=False)

# 4. bonus: do night users order more in the day too?  Difference-in-differences (observational).
base = u[u.pre_orders >= 0]
did = []
for name, g in [("night users", base[base.night_user == 1]), ("non-night users", base[base.night_user == 0])]:
    did.append((name, len(g), g.pre_orders.mean() / 8, g.d_orders.mean() / 8, (g.d_orders - g.pre_orders).mean() / 8))
pd.DataFrame(did, columns=["segment", "users", "day_orders_per_week_pre", "day_orders_per_week_post", "change"]).to_csv(R / "habit_did.csv", index=False)
a = base.loc[base.night_user == 1, "d_orders"] - base.loc[base.night_user == 1, "pre_orders"]
b = base.loc[base.night_user == 0, "d_orders"] - base.loc[base.night_user == 0, "pre_orders"]
d, se = (a.mean() - b.mean()) / 8, np.sqrt(a.var() / len(a) + b.var() / len(b)) / 8
pd.DataFrame([(d, d - 1.96 * se, d + 1.96 * se)], columns=["did_day_orders_per_week", "ci_low", "ci_high"]).to_csv(R / "habit_did_test.csv", index=False)

for f in ["exp_balance", "exp_effects", "exp_cuped", "exp_weekly", "exp_novelty_test", "habit_did", "habit_did_test"]:
    print("\n==", f); print(pd.read_csv(R / f"{f}.csv").round(5).to_string(index=False))
