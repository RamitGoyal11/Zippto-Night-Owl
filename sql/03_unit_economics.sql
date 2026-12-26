-- margin_by_band_city
WITH o AS (
  SELECT hour_band, city, COUNT(*) AS orders, SUM(gmv) AS gmv, SUM(discount) AS discount,
         SUM(0.22*(gmv-discount)) AS goods_margin, SUM(delivery_fee) AS delivery_fee,
         SUM(net_revenue) AS net_revenue, SUM(rider_cost) AS rider, SUM(packaging_cost) AS packaging
  FROM orders WHERE since_launch = 1 GROUP BY hour_band, city
), s AS (SELECT '00-04' AS hour_band, city, SUM(store_cost) AS store FROM store_nights GROUP BY city)
SELECT o.*, COALESCE(s.store,0) AS store,
       ROUND((net_revenue - rider - packaging - COALESCE(s.store,0)) / orders, 2) AS cm_per_order
FROM o LEFT JOIN s USING (hour_band, city) ORDER BY hour_band, city;

-- weekly
SELECT week_start, is_night, COUNT(*) AS orders, ROUND(AVG(gmv),2) AS aov,
       ROUND(AVG(net_revenue - rider_cost - packaging_cost),2) AS cm_before_store
FROM orders GROUP BY 1,2 ORDER BY 1,2;
