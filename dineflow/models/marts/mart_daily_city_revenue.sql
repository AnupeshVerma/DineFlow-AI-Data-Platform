WITH daily AS (
    SELECT
        order_date,
        city,
        COUNT(*) AS orders,
        COUNT(CASE WHEN is_delivered THEN 1 END) AS delivered_orders,
        COUNT(CASE WHEN order_status = 'Cancelled' THEN 1 END) AS cancelled_orders,
        SUM(CASE WHEN is_delivered THEN sales_amount ELSE 0 END) AS gmv
    FROM {{ ref('fct_orders') }}
    GROUP BY 1, 2
)

SELECT
    order_date,
    city,
    orders,
    delivered_orders,
    ROUND(1.0 * cancelled_orders / orders, 4) AS cancel_rate,
    gmv,      -- gross merchandise value
    ROUND(COALESCE(1.0 * gmv / NULLIF(delivered_orders, 0), 0), 2) AS aov      -- avg_order_value
FROM daily
