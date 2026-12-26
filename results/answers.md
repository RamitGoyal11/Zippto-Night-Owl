# The 12 questions

Tables are built by `sql/01_clean.sql`.

## Q1

```sql
SELECT COUNT(*) AS delivered_orders FROM orders;
```

```
 delivered_orders
           316981
```

## Q2

```sql
SELECT city, ROUND(SUM(gmv),2) AS gmv, ROUND(SUM(refund_amt),2) AS refunds,
       ROUND(SUM(gmv - refund_amt),2) AS net_gmv,
       RANK() OVER (ORDER BY SUM(gmv - refund_amt) DESC) AS rnk
FROM orders WHERE since_launch = 1 GROUP BY city ORDER BY rnk;
```

```
     city         gmv   refunds     net_gmv  rnk
Bengaluru 32768928.70 645156.96 32123771.74    1
   Mumbai 29750190.00 586162.51 29164027.49    2
 Gurugram 17351666.92 334294.26 17017372.66    3
Hyderabad 17133019.82 317167.30 16815852.52    4
```

## Q3

```sql
SELECT ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct FROM orders WHERE since_launch = 1;
```

```
 night_share_pct
           16.89
```

## Q4

```sql
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, ROUND(AVG(gmv),2) AS aov
FROM orders WHERE since_launch = 1 GROUP BY is_night ORDER BY is_night DESC;
```

```
period    aov
 night 475.08
   day 575.30
```

## Q5

```sql
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, ROUND(100.0 * AVG(on_time),2) AS on_time_pct
FROM orders WHERE since_launch = 1 GROUP BY is_night ORDER BY is_night DESC;
```

```
period  on_time_pct
 night        80.31
   day        66.58
```

## Q6

```sql
WITH t AS (
  SELECT is_night, COUNT(*) AS n, SUM(net_revenue - rider_cost - packaging_cost) AS before_store
  FROM orders WHERE since_launch = 1 GROUP BY is_night
)
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period,
       ROUND((before_store - CASE is_night WHEN 1 THEN (SELECT SUM(store_cost) FROM store_nights) ELSE 0 END) / n, 2) AS cm_per_order
FROM t ORDER BY is_night DESC;
```

```
period  cm_per_order
 night        -21.52
   day         97.17
```

## Q7

```sql
WITH o AS (
  SELECT city, COUNT(*) AS n, SUM(net_revenue - rider_cost - packaging_cost) AS before_store
  FROM orders WHERE since_launch = 1 AND is_night = 1 GROUP BY city
), s AS (SELECT city, SUM(store_cost) AS store_cost FROM store_nights GROUP BY city)
SELECT city, ROUND((before_store - store_cost) / n, 2) AS cm_per_night_order
FROM o JOIN s USING (city) ORDER BY cm_per_night_order;
```

```
     city  cm_per_night_order
Hyderabad              -52.14
 Gurugram              -50.65
   Mumbai               -9.41
Bengaluru               -1.77
```

## Q8

```sql
WITH c AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE since_launch = 1 AND is_night = 1 GROUP BY customer_id)
SELECT COUNT(*) AS night_customers, SUM(n >= 2) AS repeaters, ROUND(100.0 * SUM(n >= 2) / COUNT(*), 2) AS repeat_pct FROM c;
```

```
 night_customers  repeaters  repeat_pct
            8968       7687       85.72
```

## Q9

```sql
SELECT CASE is_night WHEN 1 THEN 'night' ELSE 'day' END AS period, ROUND(100.0 * SUM(refund_amt) / SUM(gmv), 2) AS refund_rate_pct
FROM orders WHERE since_launch = 1 GROUP BY is_night ORDER BY is_night DESC;
```

```
period  refund_rate_pct
 night             2.72
   day             1.81
```

## Q10

```sql
SELECT (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(DISTINCT order_id) FROM raw_orders) AS duplicate_rows_removed;
```

```
 duplicate_rows_removed
                   3702
```

## Q11

```sql
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE created_at LIKE '%Z';
```

```
 utc_rows
   102224
```

## Q12

```sql
WITH users AS (SELECT experiment_group, COUNT(*) AS users FROM assignment GROUP BY 1),
     n AS (SELECT experiment_group, COUNT(*) AS night_orders FROM orders WHERE since_launch = 1 AND is_night = 1 GROUP BY 1),
     r AS (SELECT experiment_group, users, night_orders, 1.0 * night_orders / users AS per_user FROM users JOIN n USING (experiment_group))
SELECT experiment_group, users, night_orders, ROUND(per_user, 4) AS night_orders_per_user,
       ROUND(100.0 * (per_user / (SELECT per_user FROM r WHERE experiment_group = 'control') - 1), 2) AS lift_pct
FROM r ORDER BY experiment_group DESC;
```

```
experiment_group  users  night_orders  night_orders_per_user  lift_pct
   free_delivery  21098         15754                 0.7467     14.85
         control  20902         13589                 0.6501      0.00
```
