import json
import re
from decimal import Decimal

import pandas as pd
import streamlit as st
from openai import OpenAI
from dotenv import load_dotenv

from db import DB_TARGET, get_connection

load_dotenv()

MODEL = "gpt-4o-mini"
DATABASE = "Snowflake" if DB_TARGET == "snowflake" else "PostgreSQL"
MAX_ROWS = 1000
FORBIDDEN_WORDS = ['drop', 'delete', 'truncate', 'alter', 'update', 'insert', 'create', 'merge', 'grant', 'revoke']

EXAMPLE_QUESTIONS = [
    "Top 10 cities by GMV",
    "Which cuisine has the most orders?",
    "Average delivery time by city, worst first",
    "Cancel rate by payment method"
]

SCHEMA = """
Tables available. Use bare table names, no database or schema prefix.

fct_orders(order_id, order_timestamp, order_date, customer_id, restaurant_id, city, cuisine,
           payment_method, order_status, is_delivered, items_count, sales_amount, discount,
           delivery_fee, gst, customer_rating, delivery_time_min)
fct_order_items(order_item_id, order_id, restaurant_id, f_id, order_date, city, price, quantity, line_amount)
dim_restaurants(restaurant_id, restaurant_name, city, cuisine, rating, rating_count, cost_for_two)
dim_customer(customer_id, customer_name, age, age_segment, gender, occupation, income_band)
dim_food(f_id, food_name, veg_or_non_veg)
dim_date(date_day, year, month, month_name, day_name, is_weekend)
mart_daily_city_revenue(order_date, city, orders, delivered_orders, cancel_rate, gmv, aov)
mart_restaurant_performance(restaurant_id, restaurant_name, city, cuisine,
                            orders, revenue, avg_customer_rating, avg_delivery_min)
mart_delivery_sla(city, order_hour, delivered_orders, p50, p90)

Notes:
- gmv means delivered revenue. Prefer the mart_ tables when they fit the question.
- p50 and p90 are the median and 90th percentile delivery time in minutes.
- cancel_rate is per city per day. For any other grouping, calculate it from fct_orders.
- is_delivered is a boolean. order_status is 'Delivered', 'Cancelled' or 'Refunded'.
- payment_method is 'Card', 'COD', 'NetBanking', 'UPI' or 'Wallet'.
"""

SYSTEM_PROMPT = f"""
You are a {DATABASE} SQL expert. Write ONE SELECT query that answers the question.

Rules:
- SELECT queries only, never modify data.
- Use bare table names (fct_orders, not dineflow.marts.fct_orders).
- Add a LIMIT of 100 or less, unless the question asks for a single total.
- Multiply by 1.0 before dividing two counts, and use NULLIF to avoid dividing by zero.
- Cast to NUMERIC before using ROUND with decimal places.
- Use NULLS LAST when sorting in descending order.
- Reply as JSON in this exact format: {{"sql": "your query here"}}

{SCHEMA}
"""

client = OpenAI()


def generate_sql(question):
    response = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        response_format = {"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question}
        ]
    )
    answer = response.choices[0].message.content
    sql = json.loads(answer)["sql"]
    return sql.strip().rstrip(";")


def is_safe(sql):
    sql_lower = sql.lower()

    # One query only, and it must be a SELECT (or WITH ... SELECT)
    if ";" in sql_lower or not re.match(r"(select|with)\b", sql_lower):
        return False

    # Match whole words, so a column such as "last_updated" is not blocked
    return not re.search(rf"\b({'|'.join(FORBIDDEN_WORDS)})\b", sql_lower)


def run_query(sql):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        if DB_TARGET == "snowflake":
            cursor.execute("USE ROLE DBT_ROLE")
            cursor.execute("USE SCHEMA DINEFLOW.MARTS")
        else:
            # The database itself refuses any write, whatever SQL the model produces
            conn.set_session(readonly=True)
            cursor.execute("SET search_path TO marts")
            cursor.execute("SET statement_timeout TO '60s'")

        cursor.execute(sql)
        columns = [col[0].lower() for col in cursor.description]
        df = pd.DataFrame(cursor.fetchmany(MAX_ROWS), columns=columns)
    finally:
        conn.close()

    # Databases return exact decimals, which charts cannot plot
    for col in df.columns:
        if df[col].map(lambda value: isinstance(value, Decimal)).any():
            df[col] = df[col].astype(float)
    return df


st.title("Chat with your DineFlow data")
st.caption(f"Ask in English, {MODEL} writes the SQL, {DATABASE} runs it")

with st.sidebar:
    st.header("Example Questions")
    for example in EXAMPLE_QUESTIONS:
        st.markdown(f"- {example}")

question = st.text_input("Enter your question here", placeholder="e.g. Top 10 restaurants by revenue in Bangalore")

if question:
    try:
        sql = generate_sql(question)
        st.code(sql, language="sql")

        if is_safe(sql):
            df = run_query(sql)
            st.success(f"{len(df)} rows returned.")
            st.dataframe(df, hide_index=True)

            if len(df.columns) == 2 and pd.api.types.is_numeric_dtype(df.iloc[:, 1]):
                st.bar_chart(df, x=df.columns[0], y=df.columns[1])
        else:
            st.error("The generated SQL query is not safe to run.")

    except Exception as e:
        st.error(f"Could not answer the question: {e}")
