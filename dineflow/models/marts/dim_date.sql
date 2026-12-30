WITH spine AS (
    -- The end date is exclusive, so this covers 2024-01-01 to 2026-12-31
    {{ dbt.date_spine(
        datepart = "day",
        start_date = "CAST('2024-01-01' AS DATE)",
        end_date = "CAST('2027-01-01' AS DATE)"
    ) }}
),

days AS (
    SELECT CAST(date_day AS DATE) AS date_day
    FROM spine
)

SELECT
    date_day,
    CAST(EXTRACT(YEAR FROM date_day) AS INTEGER) AS year,
    CAST(EXTRACT(MONTH FROM date_day) AS INTEGER) AS month,
    TO_CHAR(date_day, 'Mon') AS month_name,
    TO_CHAR(date_day, 'Dy') AS day_name,
    TO_CHAR(date_day, 'Dy') IN ('Sat', 'Sun') AS is_weekend
FROM days
