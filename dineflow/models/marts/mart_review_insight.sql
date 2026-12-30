{{ config(tags=['ai'])}}

SELECT 
    rr.city,
    e.topic,
    e.sentiment_label,
    COUNT(*) AS reviews,
    CAST(AVG(e.sentiment_score) AS DECIMAL(10, 3)) AS avg_sentiment_score,
    ROUND(AVG(rr.rating), 2) AS avg_star_rating,
    COUNT(e.key_issue) AS flagged_issues
FROM {{ source('ai', 'review_enriched')}} e
INNER JOIN {{ ref('stg_reviews')}} rr USING (review_id)
GROUP BY 1, 2, 3