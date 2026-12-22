-- Zippto Night Owl: The 12 Business Questions (SQLite / ANSI SQL)
-- Definitions:
--   Night = 00:00 to 04:00 IST (ist_hour IN (0, 1, 2, 3))
--   Day   = all other hours
--   Since launch = created_at_ist >= '2026-09-28 00:00:00'
--   Cleaned delivered orders = table `orders_delivered` (test orders removed,
--   deduplicated by order_id, city standardized, UTC->IST converted, refunds joined).

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- Q1
SELECT COUNT(*) AS delivered_orders_16w
FROM orders_delivered;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked.
-- Q2
SELECT
    city,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(SUM(gmv - refund_amount), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank
FROM orders_delivered
WHERE since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: Share of orders since launch that are night orders (%).
-- Q3
SELECT
    SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_post_launch_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM orders_delivered
WHERE since_launch = 1;

-- Q4: Average order value (GMV) of night orders and of day orders since launch.
-- Q4
SELECT
    day_night,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS avg_order_value_gmv
FROM orders_delivered
WHERE since_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;

-- Q5: On-time % (delivered within promised minutes) for night and day orders since launch.
-- Q5
SELECT
    day_night,
    COUNT(*) AS orders,
    SUM(on_time) AS on_time_orders,
    ROUND(100.0 * AVG(on_time), 2) AS on_time_pct
FROM orders_delivered
WHERE since_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;

-- Q6: Contribution margin per order for night and day orders since launch
-- (net revenue after discounts, minus rider cost, packaging and night store cost,
--  including store-nights with no orders).
-- Q6
WITH order_cm AS (
    SELECT
        day_night,
        COUNT(*) AS orders,
        SUM(net_revenue) AS total_net_revenue,
        SUM(rider_cost_per_order) AS total_rider_cost,
        SUM(packaging_cost) AS total_packaging_cost
    FROM orders_delivered
    WHERE since_launch = 1
    GROUP BY day_night
),
store_night_cost AS (
    SELECT SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
)
SELECT
    o.day_night,
    o.orders,
    ROUND(
        (o.total_net_revenue - o.total_rider_cost - o.total_packaging_cost
         - CASE WHEN o.day_night = 'Night' THEN s.total_night_store_cost ELSE 0.0 END
        ) / o.orders,
        2
    ) AS contribution_margin_per_order
FROM order_cm o
CROSS JOIN store_night_cost s
ORDER BY o.day_night DESC;

-- Q7: Which city has the most negative contribution margin per night order?
-- Q7
WITH city_night_orders AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue - rider_cost_per_order - packaging_cost) AS var_cm
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY city
),
city_store_cost AS (
    SELECT
        city,
        SUM(night_store_cost) AS total_night_store_cost
    FROM store_nights
    GROUP BY city
)
SELECT
    o.city,
    o.night_orders,
    ROUND((o.var_cm - s.total_night_store_cost) / o.night_orders, 2) AS cm_per_night_order
FROM city_night_orders o
JOIN city_store_cost s ON o.city = s.city
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate: of customers with >=1 night order since launch, % who placed 2 or more.
-- Q8
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
-- Q9
SELECT
    day_night,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM orders_delivered
WHERE since_launch = 1
GROUP BY day_night
ORDER BY day_night DESC;

-- Q10: How many duplicate order rows did you remove?
-- (Total duplicate order_id rows across raw orders; non-test duplicates = 3,685)
-- Q10
SELECT
    COUNT(*) - COUNT(DISTINCT order_id) AS total_raw_duplicate_rows,
    SUM(CASE WHEN is_test = 'False' THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN is_test = 'False' THEN order_id END) AS nontest_duplicate_rows_removed
FROM orders_raw;

-- Q11: How many raw rows have timestamps stamped in UTC?
-- Q11
SELECT
    COUNT(*) AS raw_utc_rows
FROM orders_raw
WHERE created_at LIKE '%Z' OR source_system = 'legacy_pos';

-- Q12: Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift.
-- Q12
WITH user_night AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(SUM(CASE WHEN o.since_launch = 1 AND o.is_night = 1 THEN 1 ELSE 0 END), 0) AS night_orders
    FROM experiment_assignment e
    LEFT JOIN orders_delivered o ON e.customer_id = o.customer_id
    GROUP BY e.customer_id, e.experiment_group
),
grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        1.0 * SUM(night_orders) / COUNT(*) AS night_orders_per_user
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(night_orders_per_user, 4) AS night_orders_per_user,
    ROUND(
        100.0 * (
            MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders_per_user END) OVER ()
            - MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER ()
        ) / MAX(CASE WHEN experiment_group = 'control' THEN night_orders_per_user END) OVER (),
        2
    ) AS pct_lift_vs_control
FROM grp
ORDER BY experiment_group DESC;
