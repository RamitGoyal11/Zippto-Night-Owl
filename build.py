"""Load the raw CSVs into SQLite, run sql/, write results/ and data/.
Usage: python build.py path/to/unzipped_dataset"""
import csv, gzip, re, sqlite3, sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).parent
raw = Path(sys.argv[1])
db = sqlite3.connect(ROOT / "zippto.db")

for table, name in [("raw_orders", "orders"), ("stores", "stores"), ("assignment", "experiment_assignment"),
                    ("rider_cost", "cost_rider_by_hour"), ("customers", "customers")]:
    df = pd.read_csv(raw / f"{name}.csv", dtype=None if name == "cost_rider_by_hour" else str, keep_default_na=False)
    df.to_sql(table, db, index=False, if_exists="replace")

db.executescript((ROOT / "sql/01_clean.sql").read_text())
db.execute("CREATE INDEX IF NOT EXISTS ix_o ON orders(since_launch, is_night)")

def blocks(path):
    parts = re.split(r"^-- (\w+)\n", (ROOT / path).read_text(), flags=re.M)[1:]
    return {name: sql.strip() for name, sql in zip(parts[::2], parts[1::2])}

answers = []
for name, sql in blocks("sql/02_questions.sql").items():
    res = pd.read_sql(sql, db)
    res.to_csv(ROOT / f"results/{name}.csv", index=False)
    answers.append(f"## {name.upper()}\n\n```sql\n{sql}\n```\n\n```\n{res.to_string(index=False)}\n```\n")
    print(name, "\n", res.to_string(index=False))
(ROOT / "results/answers.md").write_text("# The 12 questions\n\nTables are built by `sql/01_clean.sql`.\n\n" + "\n".join(answers))

for name, sql in blocks("sql/03_unit_economics.sql").items():
    pd.read_sql(sql, db).to_csv(ROOT / f"results/{name}.csv", index=False)

# compact extracts for the dashboard and Python analysis
cols = ["order_id","customer_id","store_id","city","ts_ist","order_date","week_start","hour_band","is_night","since_launch",
        "experiment_group","gmv","discount","delivery_fee","refund_amt","on_time","net_revenue","rider_cost","packaging_cost"]
pd.read_sql(f"SELECT {','.join(cols)} FROM orders", db).to_csv(ROOT / "data/orders_clean.csv.gz", index=False,
    compression={"method": "gzip", "mtime": 0})
pd.read_sql("SELECT * FROM store_nights", db).to_csv(ROOT / "data/store_nights.csv", index=False)
pd.read_sql("SELECT a.customer_id, a.experiment_group, c.city, c.signup_date FROM assignment a JOIN customers c USING (customer_id)", db
    ).to_csv(ROOT / "data/users.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})

# data quality log: before / after counts
q = lambda s: db.execute(s).fetchone()[0]
log = {
 "raw_rows": q("SELECT COUNT(*) FROM raw_orders"),
 "duplicate_rows": q("SELECT (SELECT COUNT(*) FROM raw_orders)-(SELECT COUNT(*) FROM dedup_orders)"),
 "exact_duplicate_rows": q("SELECT (SELECT COUNT(*) FROM raw_orders)-(SELECT COUNT(*) FROM (SELECT DISTINCT * FROM raw_orders))"),
 "city_variant_rows": q("SELECT COUNT(*) FROM raw_orders WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')"),
 "city_spellings_before": q("SELECT COUNT(DISTINCT city) FROM raw_orders"),
 "utc_rows": q("SELECT COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z'"),
 "night_flag_changed_by_tz": q("""SELECT COUNT(*) FROM raw_orders r WHERE created_at LIKE '%Z' AND
   (CAST(substr(created_at,12,2) AS INT)<4) != (CAST(strftime('%H',datetime(replace(replace(created_at,'T',' '),'Z',''),'+330 minutes')) AS INT)<4)"""),
 "refund_rows_raw": q("SELECT COUNT(*) FROM raw_orders WHERE status='REFUNDED'"),
 "refunded_orders": q("SELECT COUNT(*) FROM refunds"),
 "test_rows_raw": q("SELECT COUNT(*) FROM raw_orders WHERE is_test='True'"),
 "test_rows_after_dedup": q("SELECT COUNT(*) FROM dedup_orders WHERE is_test=1"),
 "refund_rows_after_dedup": q("SELECT COUNT(*) FROM dedup_orders WHERE status='REFUNDED' AND is_test=0"),
 "cancelled_after_dedup": q("SELECT COUNT(*) FROM dedup_orders WHERE status='CANCELLED' AND is_test=0"),
 "after_dedup": q("SELECT COUNT(*) FROM dedup_orders"),
 "clean_delivered": q("SELECT COUNT(*) FROM orders"),
 "store_nights": q("SELECT COUNT(*) FROM store_nights"),
 "empty_store_nights": q("SELECT COUNT(*) FROM store_nights WHERE night_orders=0"),
}
pd.DataFrame(log.items(), columns=["check", "count"]).to_csv(ROOT / "results/data_quality.csv", index=False)
print(log)
