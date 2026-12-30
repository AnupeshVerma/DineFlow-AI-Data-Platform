-- Here the source is from source that we have defined in the __sources.yml file.

SELECT 
    {{ try_to_number('user_id') }} AS customer_id,
    name AS customer_name,
    LOWER(email) AS email,
    {{ try_to_number('age') }} AS age,
    gender,
    marital_status,
    occupation,
    monthly_income AS income_band,
    education,
    {{ try_to_number('family_size') }} AS family_size
FROM {{ source('raw', 'users') }}
WHERE {{ try_to_number('user_id') }} IS NOT NULL