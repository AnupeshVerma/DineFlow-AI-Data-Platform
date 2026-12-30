# DineFlow AI Data Platform

**An end-to-end data platform for a food delivery business. It turns 35 million rows of raw data in Amazon S3 into tested, analytics-ready tables, then uses LLMs to analyse customer reviews and answer questions in plain English.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-017CEE?logo=apacheairflow&logoColor=white)
![Snowflake](https://img.shields.io/badge/Snowflake-29B5E8?logo=snowflake&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![AWS S3](https://img.shields.io/badge/AWS%20S3-569A31)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-412991)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)

## Highlights

- **Works at scale:** models 10 million orders and 23 million order items across 552 cities.
- **Runs on two warehouses:** the same dbt models, Airflow DAG and AI apps run on Snowflake or PostgreSQL. On the local setup branch, one environment variable switches between them.
- **Safe to re-run:** the PostgreSQL loader skips files it has already loaded, reloads files that changed, and never leaves a table half-loaded.
- **Tested data:** 16 automated dbt tests check uniqueness, missing values, valid statuses and links between tables on every run.
- **Three AI features:** review classification, a review chatbot (RAG) and natural-language querying (Text-to-SQL).

## Branches

| Branch | Warehouse | Use it to |
|---|---|---|
| `main` | Snowflake | Run the project on Snowflake |
| `feature/local_setup` | PostgreSQL or Snowflake | Run everything locally in Docker, without a Snowflake account |

The PostgreSQL features described below are on `feature/local_setup`.

## Architecture

```mermaid
flowchart LR
    S3[("Amazon S3<br/>raw CSV files")]

    subgraph WH["Warehouse: Snowflake or PostgreSQL"]
        direction LR
        RAW["Raw<br/>7 tables"] --> STG["Staging<br/>7 dbt views"] --> MARTS["Marts<br/>10 dbt tables"]
    end

    subgraph AI["AI layer: OpenAI and Streamlit"]
        ENRICH["Review enrichment"]
        RAG["Review chatbot"]
        SQL["Text-to-SQL"]
    end

    S3 --> RAW
    RAW --> ENRICH
    ENRICH --> MARTS
    STG --> RAG
    MARTS --> SQL
    AF["Apache Airflow"] -. "loads" .-> RAW
    AF -. "builds and tests" .-> STG
```

| Layer | What happens |
|---|---|
| **Ingestion** | Snowflake loads the files with `COPY INTO` from an S3 stage. PostgreSQL uses a custom Python loader. |
| **Staging** | dbt views clean, cast and standardise the raw data. |
| **Marts** | dbt builds a star schema and business summary tables. The two large fact tables update incrementally. |
| **Orchestration** | An Airflow DAG runs daily. It loads new files, builds and tests the dbt models, labels new reviews with an LLM, then builds the review insights table. |
| **AI** | Python and Streamlit apps use OpenAI models on top of the warehouse. |

![Airflow DAG run](docs/images/airflow_dag.png)

## Business questions it answers

| Question | Table |
|---|---|
| How do revenue, average order value and cancellation rate vary by city and day? | `mart_daily_city_revenue` |
| How long do deliveries take in each city, by hour (median and 90th percentile)? | `mart_delivery_sla` |
| Which restaurants earn the most, and how are they rated? | `mart_restaurant_performance` |
| What do customers praise or complain about in each city? | `mart_review_insight` |

These are built on the labelled reviews, two fact tables (`fct_orders`, `fct_order_items`) and four dimensions (`dim_customer`, `dim_restaurants`, `dim_food`, `dim_date`).

![dbt lineage graph](docs/images/dbt_lineage.png)

## AI features

### Review enrichment
Turns free-text reviews into structured data. An LLM labels each review with a sentiment, a score, a topic and the key issue, and the results are saved to the warehouse. Reviews that are already labelled are skipped, so they are not paid for twice.

### Review chatbot (RAG)
Answers questions such as "What are the most common complaints about delivery?" It finds the most relevant reviews using embeddings, answers only from those reviews, and shows them alongside the answer.

![Review chatbot](docs/images/rag_chat.png)

### Text-to-SQL
Turns a question such as "Top 10 cities by GMV" into SQL, runs it on the marts, and shows the query, the results and a chart. A safety check allows only `SELECT` queries and blocks statements that would change data.

![Text-to-SQL app](docs/images/text_to_sql.png)

## Engineering decisions

**Why two warehouses?** The project was first built on Snowflake. Adding PostgreSQL lets anyone run it in Docker without a paid warehouse, and keeps the Snowflake path available.

**How does one set of dbt models run on both?** The models use SQL that both databases support. Where they differ, such as Snowflake's `TRY_TO_NUMBER`, a small dbt macro generates the right SQL for each.

**Why a custom loader for PostgreSQL?** Snowflake's `COPY INTO` remembers which files it has loaded, and PostgreSQL has no equivalent. The loader keeps its own load history and loads each table in a single transaction.

**How is messy source data handled?** Dimension files are loaded as text and cleaned in dbt, where invalid numbers become `NULL`. On PostgreSQL, a bad row in a fact file stops the load, so row counts stay exact.

## Getting started

The quickest way to run the project is locally on PostgreSQL. You need Docker, AWS credentials with read access to the source files, and an OpenAI API key.

```bash
git clone -b feature/local_setup https://github.com/AnupeshVerma/DineFlow-AI-Data-Platform.git
cd DineFlow-AI-Data-Platform/airflow
# Add your AWS credentials and OpenAI key to .env
docker compose build
docker compose up -d
```

Open http://localhost:8080, log in with `admin` / `admin`, and turn on the `dineflow_batch` DAG.

- **[INSTRUCTIONS.md](INSTRUCTIONS.md):** full setup for PostgreSQL and Snowflake
- **[COMMANDS.md](COMMANDS.md):** command reference

## Project structure

```
├── airflow/      Airflow DAG, Dockerfile and Docker Compose setup
├── ai/           Review enrichment, review chatbot and Text-to-SQL
├── dineflow/     dbt project: staging models, marts, tests and macros
├── postgres/     S3 to PostgreSQL loader and raw tables (feature/local_setup only)
├── snowflake/    Snowflake setup, S3 integration and load scripts
└── docs/images/  Screenshots
```
