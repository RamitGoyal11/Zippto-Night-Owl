-- SQLite. raw_orders, stores, assignment are loaded as-is by build.py.

-- Step 1: standardise every raw row (city spelling, one clock).
DROP TABLE IF EXISTS stg_orders;
CREATE TABLE stg_orders AS
SELECT order_id, customer_id, store_id, rider_id,
       CASE lower(trim(city))
            WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
            WHEN 'mumbai'    THEN 'Mumbai'    WHEN 'bombay'    THEN 'Mumbai'
            WHEN 'gurugram'  THEN 'Gurugram'  WHEN 'gurgaon'   THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd'       THEN 'Hyderabad'
       END AS city,
       -- legacy_pos stamps UTC (ends in Z); app stamps IST. IST = UTC + 5h30.
       CASE WHEN created_at LIKE '%Z'
            THEN datetime(replace(replace(created_at,'T',' '),'Z',''), '+330 minutes')
            ELSE created_at END AS ts_ist,
       source_system, status,
       CAST(gmv AS REAL) AS gmv, CAST(discount AS REAL) AS discount,
       CAST(delivery_fee AS REAL) AS delivery_fee, promo_code,
       CAST(promised_minutes AS REAL) AS promised_minutes,
       CAST(NULLIF(delivered_minutes,'') AS REAL) AS delivered_minutes,
       CASE WHEN is_test = 'True' THEN 1 ELSE 0 END AS is_test
FROM raw_orders;

-- Step 2: one row per order_id. Copies differ only in city spelling / timestamp format,
-- so after step 1 they are identical. The app copy is kept.
DROP TABLE IF EXISTS dedup_orders;
CREATE TABLE dedup_orders AS
SELECT * FROM (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY source_system) AS rn FROM stg_orders
) WHERE rn = 1;

-- Step 3: refunds are separate negative rows "<order_id>-R", stamped 6 hours later.
-- They belong to the parent order (so a night order's refund is a night refund).
DROP TABLE IF EXISTS refunds;
CREATE TABLE refunds AS
SELECT substr(order_id, 1, length(order_id) - 2) AS order_id, -SUM(gmv) AS refund_amt
FROM dedup_orders WHERE status = 'REFUNDED' AND is_test = 0
GROUP BY 1;

-- Step 4: the clean fact table: delivered, non-test orders with margin components.
DROP TABLE IF EXISTS orders;
CREATE TABLE orders AS
WITH o AS (
  SELECT d.order_id, d.customer_id, d.store_id, d.city, d.ts_ist,
         date(d.ts_ist) AS order_date,
         CAST(strftime('%H', d.ts_ist) AS INTEGER) AS hour,
         d.gmv, d.discount, d.delivery_fee, d.promo_code,
         CASE WHEN d.delivered_minutes <= d.promised_minutes THEN 1 ELSE 0 END AS on_time,
         COALESCE(r.refund_amt, 0) AS refund_amt,
         COALESCE(a.experiment_group, 'unassigned') AS experiment_group
  FROM dedup_orders d
  LEFT JOIN refunds r USING (order_id)
  LEFT JOIN assignment a USING (customer_id)
  WHERE d.status = 'DELIVERED' AND d.is_test = 0
)
SELECT o.*,
       CASE WHEN o.hour < 4 THEN 1 ELSE 0 END AS is_night,
       CASE WHEN ts_ist >= '2026-09-28 00:00:00' THEN 1 ELSE 0 END AS since_launch,
       printf('%02d-%02d', (o.hour/4)*4, (o.hour/4)*4 + 4) AS hour_band,
       date(order_date, '-' || ((CAST(strftime('%w', order_date) AS INTEGER) + 6) % 7) || ' days') AS week_start,
       0.22 * (gmv - discount) + delivery_fee AS net_revenue,
       c.rider_cost_per_order AS rider_cost,
       7.0 AS packaging_cost
FROM o JOIN rider_cost c ON c.hour = o.hour;

-- Step 5: night store cost. Every night-enabled store x every night since launch (56 nights),
-- whether or not it had an order.
DROP TABLE IF EXISTS store_nights;
CREATE TABLE store_nights AS
WITH RECURSIVE nights(d) AS (
  SELECT '2026-09-28' UNION ALL SELECT date(d, '+1 day') FROM nights WHERE d < '2026-11-22'
)
, used AS (
  SELECT store_id, order_date, COUNT(*) AS night_orders FROM orders WHERE is_night = 1 GROUP BY 1, 2
)
SELECT s.store_id, s.city, n.d AS order_date, 2300.0 AS store_cost, COALESCE(u.night_orders, 0) AS night_orders
FROM stores s CROSS JOIN nights n
LEFT JOIN used u ON u.store_id = s.store_id AND u.order_date = n.d
WHERE s.night_enabled = 'True';
