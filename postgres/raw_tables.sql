-- Postgres equivalent of snowflake/04_raw_tables.sql. Run by load_raw.py on every load.
-- Column ORDER matches the CSV files. Dimension files carry a leading unnamed index
-- column (_idx) and stay TEXT; dbt cleans and casts them.
CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.restaurants (
  _idx TEXT, id TEXT, name TEXT, city TEXT, rating TEXT, rating_count TEXT,
  cost TEXT, cuisine TEXT, lic_no TEXT, link TEXT, address TEXT, menu TEXT
);

CREATE TABLE IF NOT EXISTS raw.users (
  _idx TEXT, user_id TEXT, name TEXT, email TEXT, password TEXT, age TEXT,
  gender TEXT, marital_status TEXT, occupation TEXT, monthly_income TEXT,
  education TEXT, family_size TEXT
);

CREATE TABLE IF NOT EXISTS raw.food (
  _idx TEXT, f_id TEXT, item TEXT, veg_or_non_veg TEXT
);

CREATE TABLE IF NOT EXISTS raw.menu (
  _idx TEXT, menu_id TEXT, r_id TEXT, f_id TEXT, cuisine TEXT, price TEXT
);

CREATE TABLE IF NOT EXISTS raw.orders (
  order_id          BIGINT,
  order_timestamp   TIMESTAMP,
  order_date        DATE,
  user_id           BIGINT,
  r_id              BIGINT,
  restaurant_city   TEXT,
  cuisine           TEXT,
  items_count       INTEGER,
  sales_qty         INTEGER,
  subtotal          NUMERIC,
  discount          NUMERIC,
  delivery_fee      NUMERIC,
  gst               NUMERIC,
  sales_amount      NUMERIC,
  currency          TEXT,
  payment_method    TEXT,
  order_status      TEXT,
  customer_rating   NUMERIC,
  delivery_time_min NUMERIC
);

CREATE TABLE IF NOT EXISTS raw.order_items (
  order_item_id BIGINT,
  order_id      BIGINT,
  r_id          BIGINT,
  f_id          TEXT,
  price         NUMERIC,
  quantity      INTEGER,
  line_amount   NUMERIC
);

CREATE TABLE IF NOT EXISTS raw.reviews (
  review_id     BIGINT,
  order_id      BIGINT,
  user_id       BIGINT,
  restaurant_id BIGINT,
  rating        INTEGER,
  comment       TEXT,
  review_date   DATE
);

-- Which S3 files are already loaded (Snowflake's COPY INTO tracks this internally).
CREATE TABLE IF NOT EXISTS raw._load_history (
  table_name TEXT,
  s3_key     TEXT,
  etag       TEXT,
  row_count  BIGINT,
  loaded_at  TIMESTAMPTZ DEFAULT now(),
  PRIMARY KEY (table_name, s3_key)
);
