# Command reference

Everyday commands, in the order you would normally use them. For first-time setup, see [INSTRUCTIONS.md](INSTRUCTIONS.md).

Run each block from the project root. Sections marked **PostgreSQL** need the `feature/local_setup` branch.

## 1. Python environment

Needed for the AI apps, and for running dbt or the loader outside Docker.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r ai/requirements.txt
pip install boto3 "dbt-core==1.12.8" "dbt-postgres==1.8.*" "dbt-snowflake==1.8.*"
```

## 2. Docker and Airflow

```bash
cd airflow
docker compose build               # first time, or after changing the Dockerfile
docker compose up -d               # start, or apply changes to .env
docker compose ps                  # check status
docker compose logs -f scheduler   # follow the logs
docker compose down                # stop, keep the data
docker compose down -v             # stop and DELETE the Postgres data and Airflow history
```

| Service | Address | Login |
|---|---|---|
| Airflow | http://localhost:8080 | `admin` / `admin` |
| PostgreSQL (`feature/local_setup`) | `localhost:5433`, database `dineflow` | `dineflow` / `dineflow` |

## 3. Run the pipeline

Use the Airflow UI, or:

```bash
cd airflow
docker compose exec scheduler airflow dags unpause dineflow_batch   # turn on; starts the daily run
docker compose exec scheduler airflow dags trigger dineflow_batch   # start an extra run
```

## 4. Load raw data without Airflow (PostgreSQL)

```bash
source .venv/bin/activate
set -a; source airflow/.env; set +a

python postgres/load_raw.py                      # load new or changed files
python postgres/load_raw.py --tables food menu   # only these tables
python postgres/load_raw.py --force              # reload everything
```

## 5. dbt

On `main`, dbt uses Snowflake. On `feature/local_setup`, it uses the warehouse set in `DB_TARGET`, or PostgreSQL if it is not set.

For Snowflake, load the credentials first:

```bash
set -a; source airflow/.env; set +a
export SNOWFLAKE_PRIVATE_KEY_FILE="$PWD/airflow/dags/rsa_key.p8"
```

```bash
source .venv/bin/activate
cd dineflow

dbt debug                       # check the connection
dbt build                       # build and test everything
dbt run --select staging        # only the staging models
dbt run --select marts          # only the marts
dbt test                        # only the tests
dbt build --full-refresh        # rebuild the incremental tables from scratch

dbt docs generate
dbt docs serve --port 8081      # lineage graph; 8080 is used by Airflow
```

## 6. AI apps

```bash
source .venv/bin/activate

python ai/enrich_reviews.py        # label new reviews
streamlit run ai/rag_chat.py       # chat with the reviews
streamlit run ai/text_to_sql.py    # ask questions about the data
```

## 7. Query the warehouse (PostgreSQL)

```bash
cd airflow
docker compose exec warehouse psql -U dineflow
```

```sql
\dt marts.*
SELECT table_name, row_count, loaded_at FROM raw._load_history;
SELECT city, SUM(gmv) AS gmv FROM marts.mart_daily_city_revenue GROUP BY city ORDER BY gmv DESC LIMIT 10;
\q
```

## How the project was built

1. Set up Snowflake: warehouse, database, roles, S3 integration and raw tables.
2. Created the dbt project with `dbt init dineflow` and configured `dbt_project.yml`.
3. Defined the raw sources and built the staging views.
4. Built the marts: dimensions, incremental fact tables and business summaries.
5. Added dbt tests and documentation.
6. Orchestrated the load and dbt steps with Airflow in Docker.
7. Added the AI layer: review enrichment, review chatbot and Text-to-SQL.
8. Added PostgreSQL as a second warehouse, so the project can run locally.
