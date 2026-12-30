SELECT
    f.restaurant_id,
    r.restaurant_name,
    r.city,
    r.cuisine,
    COUNT(*) AS orders,
    SUM(CASE WHEN f.is_delivered THEN f.sales_amount ELSE 0 END) AS revenue,
    ROUND(AVG(f.customer_rating), 2) AS avg_customer_rating,
    ROUND(AVG(f.delivery_time_min), 1) AS avg_delivery_min
FROM {{ ref('fct_orders') }} AS f
LEFT JOIN {{ ref('dim_restaurants') }} AS r
    ON f.restaurant_id = r.restaurant_id
GROUP BY 1, 2, 3, 4