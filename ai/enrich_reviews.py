import json
import os
from openai import OpenAI
from dotenv import load_dotenv

from db import DB_TARGET, get_connection

load_dotenv()

MODEL = "gpt-4o-mini"

SAMPLE_N = int(os.getenv("SAMPLE_N", 5))
TOPICS = ["food quality", "delivery",  "pricing", "service", "packaging", "other"]

client = OpenAI()

SYSTEM_PROMPT = f"""
You classify customer reviews for a food delivery app.

For the review you are given, return:
- sentiment_label: positive, negative, or neutral
- sentiment_score: a number between -1.0 and 1.0
- topic: one of {TOPICS}
- key_issue: a short phrase of 6 words or less that describes the main issue in the review, if any. If there is no issue, return null.

Reply as JSON in this exact format:
{{
    "sentiment_label": "<sentiment_label>",
    "sentiment_score": <sentiment_score>,
    "topic": "<topic>",
    "key_issue": "<key_issue>"
}}
"""

def create_output_table(cursor):
    cursor.execute("CREATE SCHEMA IF NOT EXISTS AI")
    timestamp_type = "TIMESTAMP_LTZ" if DB_TARGET == "snowflake" else "TIMESTAMPTZ"
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS DINEFLOW.AI.REVIEW_ENRICHED (
            REVIEW_ID BIGINT,
            SENTIMENT_LABEL VARCHAR,
            SENTIMENT_SCORE FLOAT,
            TOPIC VARCHAR,
            KEY_ISSUE VARCHAR,
            MODEL VARCHAR,
            ENRICHED_AT {timestamp_type} DEFAULT CURRENT_TIMESTAMP
        )
    """)

def get_reviews_to_enrich(cursor):
    cursor.execute(f"""
        SELECT 
            REVIEW_ID,
            COMMENT
        FROM DINEFLOW.RAW.REVIEWS
        WHERE REVIEW_ID NOT IN (SELECT REVIEW_ID FROM DINEFLOW.AI.REVIEW_ENRICHED)
        LIMIT {SAMPLE_N}
    """)
    return cursor.fetchall()

def classify_review(comment):
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": comment}
        ]
    )
    answer = response.choices[0].message.content
    return json.loads(answer)


def save_results(cursor, results):
    """ Insert all the enriched rows into the warehouse in one go """
    print(f"Saving {len(results)} enriched reviews to {DB_TARGET}")

    cursor.executemany("""
        INSERT INTO DINEFLOW.AI.REVIEW_ENRICHED
            (review_id, sentiment_label, sentiment_score, topic, key_issue, model)
            VALUES (%s, %s, %s, %s, %s, %s)
    """, results)


def main():
    conn = get_connection()
    cursor = conn.cursor()
    create_output_table(cursor)
    reviews = get_reviews_to_enrich(cursor)

    if(len(reviews) == 0):
        print("No new reviews to enrich")
        return

    print(f"Enriching {len(reviews)} reviews")

    results = []
    for review_id, comment in reviews:
        print(f"Classifying review {review_id}: {comment}")
        try:
            labels = classify_review(comment)
            print(f"Labels for review {review_id}: {labels}")
            results.append((
                review_id,
                labels["sentiment_label"],
                labels["sentiment_score"],
                labels["topic"],
                labels["key_issue"],
                MODEL
            ))
        except Exception as e:
            print(f"Error classifying review {review_id}: {e}")

    if not results:
        # Fail loudly, so Airflow does not report success when nothing was labelled
        raise SystemExit("All reviews failed, nothing was saved")

    save_results(cursor, results)
    print(f"Saved {len(results)} enriched reviews to {DB_TARGET}")
    conn.commit()
    cursor.close()
    conn.close()

if __name__ == "__main__":
    main()