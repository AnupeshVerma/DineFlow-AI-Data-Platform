-- Here the source is from source that we have defined in the __sources.yml file.
-- The source is raw and the table is menu.

SELECT
    menu_id,
    {{ try_to_number('r_id') }} AS restaurant_id,
    f_id,
    cuisine,
    {{ try_to_decimal('price', 10, 2) }} AS price
FROM {{ source('raw', 'menu') }}
WHERE {{ try_to_number('r_id') }} IS NOT NULL