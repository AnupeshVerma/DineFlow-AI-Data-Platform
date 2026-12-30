SELECT 
    {{ try_to_number('id') }} AS restaurant_id,
    name AS restaurant_name,
    TRIM(COALESCE(REGEXP_SUBSTR(city, '[^,]+$'), city)) AS city,
    {{ try_to_decimal('rating', 3, 1) }} AS rating,
    {{ try_to_number("REGEXP_SUBSTR(rating_count, '[0-9]+')") }} AS rating_count,
    {{ try_to_number("REGEXP_SUBSTR(cost, '[0-9]+')") }} AS cost_for_two,
    cuisine,
    lic_no AS license_no
FROM {{ source('raw', 'restaurants') }}
WHERE {{ try_to_number('id') }} IS NOT NULL