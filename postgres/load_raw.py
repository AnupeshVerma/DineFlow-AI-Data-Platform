"""Load the raw CSVs from S3 into Postgres (local replacement for Snowflake's COPY INTO).

Safe to re-run: files already loaded are skipped, new files are appended, and if a
file was changed or removed in S3 the whole table is reloaded. Each table loads in one
transaction, so a failure never leaves it half-loaded.

    python load_raw.py                    # all tables
    python load_raw.py --tables food menu
    python load_raw.py --force            # reload even if nothing changed
"""
import argparse
import csv
import os
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import boto3
import psycopg2

BUCKET = os.getenv("S3_BUCKET", "dineflow-ai-pipeline-ingestion")
PREFIX = os.getenv("S3_RAW_PREFIX", "raw/")
DDL_FILE = Path(__file__).with_name("raw_tables.sql")

# Dimensions are messy source data: short/long rows are padded/trimmed.
# Facts are clean generated data: any bad row aborts the load.
DIMENSIONS = ["restaurants", "users", "food", "menu"]
FACTS = ["orders", "order_items", "reviews"]
NULL_VALUES = {"", "\\N", "NULL"}


def connect():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "dineflow"),
        user=os.getenv("POSTGRES_USER", "dineflow"),
        password=os.getenv("POSTGRES_PASSWORD") or "dineflow",
    )


def list_files(s3, table):
    """Return {key: etag} for the non-empty files in the table's S3 folder."""
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=BUCKET, Prefix=f"{PREFIX}{table}/"
    )
    return {
        obj["Key"]: obj["ETag"]
        for page in pages
        for obj in page.get("Contents", [])
        if obj["Size"] > 0
    }


def normalise(src, dst, width):
    """Rewrite a messy CSV so every row has exactly `width` columns."""
    adjusted = 0
    with open(src, newline="", encoding="utf-8", errors="replace") as fin, \
         open(dst, "w", newline="", encoding="utf-8") as fout:
        writer = csv.writer(fout)
        for row in csv.reader(line.replace("\0", "") for line in fin):
            if not row:
                continue
            if len(row) != width:
                adjusted += 1
                row = (row + [""] * width)[:width]
            writer.writerow(["" if value in NULL_VALUES else value for value in row])
    return adjusted


def copy_file(cur, s3, table, key, tmp):
    path = os.path.join(tmp, "source.csv")
    s3.download_file(BUCKET, key, path)

    if table in DIMENSIONS:
        cur.execute(f"SELECT * FROM raw.{table} LIMIT 0")
        clean = os.path.join(tmp, "clean.csv")
        adjusted = normalise(path, clean, len(cur.description))
        if adjusted:
            print(f"[{table}] {adjusted} rows had the wrong column count and were adjusted", flush=True)
        path = clean

    with open(path, "rb") as f:
        cur.copy_expert(f"COPY raw.{table} FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')", f)
    return cur.rowcount


def load_table(table, force=False):
    start = time.time()
    s3 = boto3.client("s3")
    files = list_files(s3, table)
    if not files:
        raise RuntimeError(f"no files found in s3://{BUCKET}/{PREFIX}{table}/")

    conn = connect()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT s3_key, etag FROM raw._load_history WHERE table_name = %s", (table,))
            loaded = dict(cur.fetchall())

            if force or any(files.get(key) != etag for key, etag in loaded.items()):
                cur.execute(f"TRUNCATE raw.{table}")
                cur.execute("DELETE FROM raw._load_history WHERE table_name = %s", (table,))
                loaded = {}

            pending = [key for key in files if key not in loaded]
            if not pending:
                print(f"[{table}] up to date, skipped", flush=True)
                return

            for key in pending:
                with tempfile.TemporaryDirectory() as tmp:
                    rows = copy_file(cur, s3, table, key, tmp)
                cur.execute(
                    "INSERT INTO raw._load_history (table_name, s3_key, etag, row_count) VALUES (%s, %s, %s, %s)",
                    (table, key, files[key], rows),
                )
                print(f"[{table}] {key}: {rows:,} rows", flush=True)
            cur.execute(f"ANALYZE raw.{table}")
    finally:
        conn.close()
    print(f"[{table}] done in {time.time() - start:.0f}s", flush=True)


def main():
    tables = DIMENSIONS + FACTS
    parser = argparse.ArgumentParser(description="Load raw CSVs from S3 into Postgres")
    parser.add_argument("--tables", nargs="+", choices=tables, default=tables)
    parser.add_argument("--force", action="store_true", help="reload even if nothing changed")
    args = parser.parse_args()

    conn = connect()
    with conn, conn.cursor() as cur:
        cur.execute(DDL_FILE.read_text())
    conn.close()

    failed = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {table: pool.submit(load_table, table, args.force) for table in args.tables}
        for table, job in jobs.items():
            try:
                job.result()
            except Exception as error:
                failed.append(table)
                print(f"[{table}] FAILED: {error}", file=sys.stderr, flush=True)
    if failed:
        sys.exit(f"Load failed for: {', '.join(failed)}")


if __name__ == "__main__":
    main()
