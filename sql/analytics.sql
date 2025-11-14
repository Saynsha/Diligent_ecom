-- Analytics queries for ecom.db

-- 1. Top 20 customers by total revenue from successful payments
SELECT
    c.customer_id,
    c.first_name || ' ' || c.last_name AS customer_name,
    c.email,
    SUM(p.amount) AS total_revenue,
    COUNT(DISTINCT p.payment_id) AS successful_payments
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN payments AS p ON p.order_id = o.order_id
WHERE p.payment_status IN ('captured', 'paid', 'authorized')
GROUP BY c.customer_id
ORDER BY total_revenue DESC
LIMIT 20;

-- 2. Daily revenue and order counts for the last 90 days (based on order date)
SELECT
    DATE(o.placed_at) AS order_date,
    COUNT(*) AS orders_count,
    SUM(o.total_amount) AS daily_revenue
FROM orders AS o
WHERE o.order_status <> 'cancelled'
  AND DATE(o.placed_at) >= DATE('now', '-90 days')
GROUP BY order_date
ORDER BY order_date DESC;

-- 3. Revenue and order counts per product category (sorted by revenue desc)
WITH line_totals AS (
    SELECT
        oi.order_id,
        oi.product_id,
        oi.total_amount
    FROM order_items AS oi
)
SELECT
    pc.category_id,
    pc.name AS category_name,
    COUNT(DISTINCT lt.order_id) AS orders_count,
    SUM(lt.total_amount) AS total_revenue
FROM line_totals AS lt
JOIN product_category_map AS pcm ON pcm.product_id = lt.product_id AND pcm.primary_flag = 1
JOIN product_categories AS pc ON pc.category_id = pcm.category_id
JOIN orders AS o ON o.order_id = lt.order_id
WHERE o.order_status <> 'cancelled'
GROUP BY pc.category_id
ORDER BY total_revenue DESC;

-- 4. Refund rate per product and per category
WITH product_orders AS (
    SELECT
        oi.product_id,
        COUNT(DISTINCT oi.order_id) AS total_orders
    FROM order_items AS oi
    JOIN orders AS o ON o.order_id = oi.order_id
    WHERE o.order_status <> 'cancelled'
    GROUP BY oi.product_id
),
product_refunds AS (
    SELECT
        oi.product_id,
        COUNT(DISTINCT r.refund_id) AS refund_count,
        COUNT(DISTINCT o.order_id) AS refunded_orders
    FROM refunds AS r
    JOIN order_items AS oi ON oi.order_item_id = r.order_item_id
    JOIN orders AS o ON o.order_id = oi.order_id
    GROUP BY oi.product_id
),
category_orders AS (
    SELECT
        pc.category_id,
        COUNT(DISTINCT oi.order_id) AS total_orders
    FROM order_items AS oi
    JOIN product_category_map AS pcm ON pcm.product_id = oi.product_id AND pcm.primary_flag = 1
    JOIN product_categories AS pc ON pc.category_id = pcm.category_id
    JOIN orders AS o ON o.order_id = oi.order_id
    WHERE o.order_status <> 'cancelled'
    GROUP BY pc.category_id
),
category_refunds AS (
    SELECT
        pc.category_id,
        COUNT(DISTINCT r.refund_id) AS refund_count,
        COUNT(DISTINCT oi.order_id) AS refunded_orders
    FROM refunds AS r
    JOIN order_items AS oi ON oi.order_item_id = r.order_item_id
    JOIN product_category_map AS pcm ON pcm.product_id = oi.product_id AND pcm.primary_flag = 1
    JOIN product_categories AS pc ON pc.category_id = pcm.category_id
    GROUP BY pc.category_id
)
SELECT
    'product' AS scope,
    p.product_id AS entity_id,
    pr.refunded_orders,
    po.total_orders,
    ROUND(100.0 * COALESCE(pr.refunded_orders, 0) / NULLIF(po.total_orders, 0), 2) AS refund_rate_pct
FROM product_orders AS po
LEFT JOIN product_refunds AS pr ON pr.product_id = po.product_id
JOIN products AS p ON p.product_id = po.product_id
UNION ALL
SELECT
    'category' AS scope,
    c.category_id AS entity_id,
    cr.refunded_orders,
    co.total_orders,
    ROUND(100.0 * COALESCE(cr.refunded_orders, 0) / NULLIF(co.total_orders, 0), 2) AS refund_rate_pct
FROM category_orders AS co
LEFT JOIN category_refunds AS cr ON cr.category_id = co.category_id
JOIN product_categories AS c ON c.category_id = co.category_id;

-- 5. Average order value per customer segment (low / medium / high spenders)
WITH customer_spend AS (
    SELECT
        o.customer_id,
        SUM(o.total_amount) AS lifetime_spend
    FROM orders AS o
    WHERE o.order_status <> 'cancelled'
    GROUP BY o.customer_id
),
customer_segments AS (
    SELECT
        customer_id,
        lifetime_spend,
        CASE
            WHEN lifetime_spend < 100 THEN 'low'
            WHEN lifetime_spend BETWEEN 100 AND 500 THEN 'medium'
            ELSE 'high'
        END AS segment
    FROM customer_spend
)
SELECT
    cs.segment,
    COUNT(DISTINCT cs.customer_id) AS customers,
    ROUND(AVG(o.total_amount), 2) AS avg_order_value
FROM customer_segments AS cs
JOIN orders AS o ON o.customer_id = cs.customer_id
WHERE o.order_status <> 'cancelled'
GROUP BY cs.segment
ORDER BY cs.segment;

-- 6. Conversion funnel: unique users who viewed, added to cart, and ordered within a date range
WITH params AS (
    SELECT
        DATE('2024-01-01') AS start_date,
        DATE('2024-03-31') AS end_date
),
viewers AS (
    SELECT DISTINCT pv.customer_id
    FROM page_views AS pv, params
    WHERE pv.customer_id IS NOT NULL
      AND DATE(pv.occurred_at) BETWEEN params.start_date AND params.end_date
),
cart_users AS (
    SELECT DISTINCT ce.customer_id
    FROM cart_events AS ce, params
    WHERE ce.customer_id IS NOT NULL
      AND DATE(ce.occurred_at) BETWEEN params.start_date AND params.end_date
),
ordering_users AS (
    SELECT DISTINCT o.customer_id
    FROM orders AS o, params
    WHERE DATE(o.placed_at) BETWEEN params.start_date AND params.end_date
)
SELECT 'viewed_product' AS stage, COUNT(*) AS users_count FROM viewers
UNION ALL
SELECT 'added_to_cart', COUNT(*) FROM cart_users
UNION ALL
SELECT 'placed_order', COUNT(*) FROM ordering_users;

