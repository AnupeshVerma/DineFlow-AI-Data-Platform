SELECT
    city,
    CAST(EXTRACT(HOUR FROM order_timestamp) AS INTEGER) AS order_hour,
    COUNT(*) AS delivered_orders,
    CAST(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_time_min) AS DECIMAL(10, 1)) AS p50,
    CAST(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY delivery_time_min) AS DECIMAL(10, 1)) AS p90
FROM {{ ref('fct_orders') }}
WHERE is_delivered
GROUP BY 1, 2
