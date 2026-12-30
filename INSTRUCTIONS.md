# Setup guide

How to set up and run DineFlow from scratch. For an overview, see [README.md](README.md). For everyday commands, see [COMMANDS.md](COMMANDS.md).

The project runs on either of two warehouses. Choose the branch to match:

| Warehouse | Branch | `DB_TARGET` | Raw data loaded by |
|---|---|---|---|
| Postgres in Docker | `feature/local_setup` | `postgres` (default) | `postgres/load_raw.py` |
| Snowflake | `main` | Not used | `COPY INTO` from an S3 stage |
| Snowflake | `feature/local_setup` | `snowflake` | `COPY INTO` from an S3 stage |

The flow is the same for both: **S3 CSV files → raw tables → dbt staging → dbt marts → AI scripts**. Airflow runs the load and dbt steps.

Run all commands from the project root unless a step says otherwise.

- [1. Before you start](#1-before-you-start)
- [2. Run locally on Postgres](#2-run-locally-on-postgres)
- [3. Run on Snowflake](#3-run-on-snowflake)
- [4. Run the AI scripts](#4-run-the-ai-scripts)
- [5. Switch between Postgres and Snowflake](#5-switch-between-postgres-and-snowflake)
- [6. Stop, reset and troubleshoot](#6-stop-reset-and-troubleshoot)

---

## 1. Before you start

Clone the project:

```bash
git clone https://github.com/AnupeshVerma/DineFlow-AI-Data-Platform.git
cd DineFlow-AI-Data-Platform
```

You need:
- Docker Desktop, running, with about 15 GB of free disk space
- Python 3.12 (for the AI scripts, or to run dbt outside Docker)
- The raw CSV files in S3, one folder per table:

```
s3://dineflow-ai-pipeline-ingestion/raw/
  restaurants/  users/  food/  menu/  orders/  order_items/  reviews/
```

---

## 2. Run locally on Postgres

Switch to the local setup branch:

```bash
git switch feature/local_setup
```

### Step 1: Create read-only AWS access

In AWS IAM, create a user with this policy, then create an access key for it:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Effect": "Allow", "Action": "s3:ListBucket",
     "Resource": "arn:aws:s3:::dineflow-ai-pipeline-ingestion"},
    {"Effect": "Allow", "Action": "s3:GetObject",
     "Resource": "arn:aws:s3:::dineflow-ai-pipeline-ingestion/raw/*"}
  ]
}
```

### Step 2: Fill in `airflow/.env`

Set `DB_TARGET=postgres`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_DEFAULT_REGION` (the bucket's region). Also set `OPENAI_API_KEY`, which the review enrichment step uses. If you have the AWS CLI, check the access. You should see seven folders:

```bash
(set -a; source airflow/.env; aws s3 ls s3://dineflow-ai-pipeline-ingestion/raw/)
```

### Step 3: Start the containers

```bash
cd airflow
docker compose build
docker compose up -d
docker compose ps
```

The first build downloads a large image. `airflow-init` runs once and exits, which is expected.

### Step 4: Run the pipeline

1. Open http://localhost:8080 and log in with `admin` / `admin`.
2. Turn on the `dineflow_batch` DAG. This starts a run by itself, and the DAG then runs daily. Use the trigger button for extra runs.

It runs four tasks:
- `reload_raw` loads the S3 files into Postgres. Files that are already loaded are skipped.
- `dbt_build_code` builds the main dbt models and runs their tests.
- `enrich_reviews` labels new reviews using OpenAI.
- `dbt_build_ai` builds `mart_review_insight` from the labelled reviews.

### Step 5: Check the data

```bash
cd airflow
docker compose exec warehouse psql -U dineflow -c "SELECT table_name, row_count FROM raw._load_history ORDER BY 1"
docker compose exec warehouse psql -U dineflow -c "SELECT * FROM marts.mart_daily_city_revenue LIMIT 5"
```

Or connect any SQL client:

| Host | Port | Database | User | Password |
|---|---|---|---|---|
| `localhost` | `5433` | `dineflow` | `dineflow` | `POSTGRES_PASSWORD` |

### Optional: run without Airflow

```bash
(cd airflow && docker compose up -d warehouse)

python3.12 -m venv .venv
source .venv/bin/activate
pip install boto3 psycopg2-binary "dbt-core==1.12.8" "dbt-postgres==1.8.*"

set -a; source airflow/.env; set +a
python postgres/load_raw.py
(cd dineflow && dbt build)
```

Loader options:

```bash
python postgres/load_raw.py --tables food menu   # only these tables
python postgres/load_raw.py --force              # reload even if nothing changed
```

---

## 3. Run on Snowflake

Use the `main` branch:

```bash
git switch main
```

### Step 1: Create the warehouse, database and role

In a Snowflake worksheet, run `snowflake/01_setup.sql`.

### Step 2: Connect Snowflake to S3

1. In AWS IAM, create a role named `snowflake-dineflow-role` with a placeholder trust policy and the same S3 read permissions as the policy in section 2.
2. In `snowflake/02_storage_integration.sql`, replace `<ROLE_ARN>` with the role's ARN, then run the file.
3. From the `DESC INTEGRATION` output, copy `STORAGE_AWS_IAM_USER_ARN` and `STORAGE_AWS_EXTERNAL_ID` into the role's trust policy.

### Step 3: Create the stage and raw tables

Run these in order:

1. `snowflake/03_stage_and_formats.sql`
2. `snowflake/04_raw_tables.sql`

The DAG reads from a stage named `DINEFLOW_RAW_STAGE_TEST`, which those files do not create. Create it and let the DAG's role use it:

```sql
USE ROLE ACCOUNTADMIN;

CREATE STAGE IF NOT EXISTS DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST
  STORAGE_INTEGRATION = DINEFLOW_S3_INT
  URL = 's3://dineflow-ai-pipeline-ingestion/raw/'
  FILE_FORMAT = DINEFLOW.RAW.CSV_FMT;

GRANT USAGE ON STAGE DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST TO ROLE DBT_ROLE;
GRANT USAGE ON FILE FORMAT DINEFLOW.RAW.CSV_FMT TO ROLE DBT_ROLE;
```

`snowflake/05_copy_into.sql` loads the tables by hand. You can skip it, because the DAG does the same load.

### Step 4: Set up key-pair login

Create an encrypted private key and its public key. You will be asked to choose a passphrase:

```bash
openssl genrsa 2048 | openssl pkcs8 -topk8 -v2 des3 -inform PEM -out airflow/dags/rsa_key.p8
openssl rsa -in airflow/dags/rsa_key.p8 -pubout -out rsa_key.pub
```

Print the public key as one line, without its header and footer:

```bash
grep -v "PUBLIC KEY" rsa_key.pub | tr -d '\n'
```

Then assign it to your user in Snowflake:

```sql
ALTER USER <your_user> SET RSA_PUBLIC_KEY = '<public key>';
```

`*.p8` files are ignored by Git. Never commit the private key.

### Step 5: Fill in `airflow/.env`

Set `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER` and `SNOWFLAKE_RSA_KEY_PASSPHRASE` (the passphrase from step 4). Also set `OPENAI_API_KEY`, which the review enrichment step uses.

On `feature/local_setup`, set `DB_TARGET=snowflake` as well.

### Step 6: Start and run

```bash
cd airflow
docker compose build
docker compose up -d
```

Open http://localhost:8080 (`admin` / `admin`), turn on `dineflow_batch`, which starts a run by itself. `reload_raw` runs `COPY INTO`, then the same three steps follow as in section 2.

### Step 7: Check the data

```sql
SELECT COUNT(*) FROM DINEFLOW.RAW.ORDERS;
SELECT * FROM DINEFLOW.MARTS.MART_DAILY_CITY_REVENUE LIMIT 5;
```

---

## 4. Run the AI scripts

Run the pipeline first, because these read the tables it creates. These scripts send review text and questions to OpenAI, which charges for usage.

1. In `ai/.env`, set `OPENAI_API_KEY`. On `feature/local_setup`, also set `DB_TARGET`. For Snowflake, also set:

```bash
SNOWFLAKE_ACCOUNT=<account identifier>
SNOWFLAKE_USER=<login name>
SNOWFLAKE_WAREHOUSE=DINEFLOW_WH
SNOWFLAKE_DATABASE=DINEFLOW
SNOWFLAKE_SCHEMA=RAW
SNOWFLAKE_PRIVATE_KEY_FILE=airflow/dags/rsa_key.p8
SNOWFLAKE_RSA_KEY_PASSPHRASE=<private key passphrase>
```

2. Install the packages:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r ai/requirements.txt
```

3. Label reviews with sentiment and topic. Each run handles 5 new reviews (`SAMPLE_N` in the script) and saves them to `ai.review_enriched`:

```bash
python ai/enrich_reviews.py
```

4. Chat with the reviews in your browser:

```bash
streamlit run ai/rag_chat.py
```

The chat app saves its sample of reviews in `review_embeddings.parquet`. Delete that file to take a new sample.

5. Ask questions about the data in plain English. The app writes a SQL query, runs it on the marts, and shows the result:

```bash
streamlit run ai/text_to_sql.py
```

Try "Top 10 cities by GMV" or "Cancel rate by payment method".

---

## 5. Switch between Postgres and Snowflake

This works on the `feature/local_setup` branch, which supports both.

1. Change `DB_TARGET` in `airflow/.env`, and in `ai/.env` if you use the AI scripts.
2. Recreate the containers so they pick up the change:

```bash
cd airflow
docker compose up -d
```

3. Trigger `dineflow_batch` (or turn it on, if it is off).
4. Delete `review_embeddings.parquet` if it exists.

Data is not copied between the two. Each one loads from S3.

---

## 6. Stop, reset and troubleshoot

### Stop the project

```bash
cd airflow
docker compose down
```

### Why the data is still there after a restart

The Postgres data is stored in a Docker volume (`warehouse_data`), not inside the container. Stopping the project removes the containers but keeps the volume, so you do not have to reload everything each time.

| Command | Containers | Postgres data and Airflow history |
|---|---|---|
| `docker compose down` | Removed | **Kept** |
| `docker compose down -v` | Removed | **Deleted** |

### Start again from an empty database

This deletes the local Postgres data and the Airflow run history. The S3 files are not affected.

1. Check that `airflow/.env` has your AWS values, because the data will be loaded from S3 again.
2. Delete the data and restart:

```bash
cd airflow
docker compose down -v
docker compose up -d
```

3. Refresh your SQL client. The `raw`, `staging` and `marts` schemas should be gone.
4. Open http://localhost:8080 and turn on `dineflow_batch`. It is off again after a reset, and turning it on starts a run by itself.
5. When the run finishes, refresh again. The schemas are back, with data. A full load and build takes about 5 minutes, depending on your connection.

### Troubleshoot

| Problem | Fix |
|---|---|
| `Cannot connect to the Docker daemon` | Start Docker Desktop. |
| `reload_raw` fails with `Unable to locate credentials` or `AccessDenied` | Check the `AWS_*` values, then run `docker compose up -d` again. |
| `reload_raw` fails with `No space left on device` | Free up disk space, or raise Docker Desktop's disk limit. |
| Port 8080 or 5433 is already in use | Stop the other program, or change the left-hand port in `airflow/docker-compose.yaml`. |
| Postgres rejects the password after you changed `POSTGRES_PASSWORD` | The password is only set when the database is first created. Use the old one, or reset with `docker compose down -v`. |
| AI scripts fail with `429` and a message about credits or quota | Add credit to your OpenAI API account. |
| `enrich_reviews` fails with `401` | Set `OPENAI_API_KEY` in `airflow/.env`, then run `docker compose up -d` again. The key in `ai/.env` is only used outside Docker. |
| A task fails | Open it in the Airflow UI and read its log, or run `docker compose logs scheduler`. |
