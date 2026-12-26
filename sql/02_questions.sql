-- q1
SELECT COUNT(*) AS delivered_orders FROM orders;

-- q2
SELECT city, ROUND(SUM(gmv),2) AS gmv, ROUND(SUM(refund_amt),2) AS refunds,
       ROUND(SUM(gmv - refund_amt),2) AS net_gmv,
       RANK() OVER (ORDER BY SUM(gmv - refund_amt) DESC) AS rnk
FROM orders WHERE since_launch = 1 GROUP BY city ORDER BY rnk;

-- q3
SELECT ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct FROM orders WHERE since_launch = 1;

-- q4
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, ROUND(AVG(gmv),2) AS aov
FROM orders WHERE since_launch = 1 GROUP BY is_night ORDER BY is_night DESC;

-- q5
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, ROUND(100.0 * AVG(on_time),2) AS on_time_pct
FROM orders WHERE since_launch = 1 GROUP BY is_night ORDER BY is_night DESC;

-- q6
WITH t AS (
  SELECT is_night, COUNT(*) AS n, SUM(net_revenue - rider_cost - packaging_cost) AS before_store
  FROM orders WHERE since_launch = 1 GROUP BY is_night
)
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       ROUND((before_store - CASE is_night WHEN 1 THEN (SELECT SUM(store_cost) FROM store_nights) ELSE 0 END) / n, 2) AS cm_per_order
FROM t ORDER BY is_night DESC;

-- q7
WITH o AS (
  SELECT city, COUNT(*) AS n, SUM(net_revenue - rider_cost - packaging_cost) AS before_store
  FROM orders WHERE since_launch = 1 AND is_night = 1 GROUP BY city
), s AS (SELECT city, SUM(store_cost) AS store_cost FROM store_nights GROUP BY city)
SELECT city, ROUND((before_store - store_cost) / n, 2) AS cm_per_night_order
FROM o JOIN s USING (city) ORDER BY cm_per_night_order;

-- q8
WITH c AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE since_launch = 1 AND is_night = 1 GROUP BY customer_id)
SELECT COUNT(*) AS night_customers, SUM(n >= 2) AS repeaters, ROUND(100.0 * SUM(n >= 2) / COUNT(*), 2) AS repeat_pct FROM c;

-- q9
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, ROUND(100.0 * SUM(refund_amt) / SUM(gmv), 2) AS refund_rate_pct
FROM orders WHERE since_launch = 1 GROUP BY is_night ORDER BY is_night DESC;

-- q10
SELECT (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(DISTINCT order_id) FROM raw_orders) AS duplicate_rows_removed;

-- q11
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- q12
WITH users AS (SELECT experiment_group, COUNT(*) AS users FROM assignment GROUP BY 1),
     n AS (SELECT experiment_group, COUNT(*) AS night_orders FROM orders WHERE since_launch = 1 AND is_night = 1 GROUP BY 1),
     r AS (SELECT experiment_group, users, night_orders, 1.0 * night_orders / users AS per_user FROM users JOIN n USING (experiment_group))
SELECT experiment_group, users, night_orders, ROUND(per_user, 4) AS night_orders_per_user,
       ROUND(100.0 * (per_user / (SELECT per_user FROM r WHERE experiment_group = 'control') - 1), 2) AS lift_pct
FROM r ORDER BY experiment_group DESC;
