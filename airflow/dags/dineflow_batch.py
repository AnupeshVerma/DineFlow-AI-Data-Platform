import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.standard.operators.bash import BashOperator

DBT = "/opt/airflow/dbt_venv/bin/dbt"
DBT_PROJECT = "/opt/airflow/dbt/dineflow"

# postgres (local) or snowflake
DB_TARGET = os.getenv("DB_TARGET", "postgres")

COPY_RAW = [
    "USE WAREHOUSE DINEFLOW_WH",
    "COPY INTO DINEFLOW.RAW.restaurants FROM @DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST/restaurants/  ON_ERROR='CONTINUE'",
    "COPY INTO DINEFLOW.RAW.users       FROM @DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST/users/        ON_ERROR='CONTINUE'",
    "COPY INTO DINEFLOW.RAW.food        FROM @DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST/food/         ON_ERROR='CONTINUE'",
    "COPY INTO DINEFLOW.RAW.menu        FROM @DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST/menu/         ON_ERROR='CONTINUE'",
    "COPY INTO DINEFLOW.RAW.orders      FROM @DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST/orders/",
    "COPY INTO DINEFLOW.RAW.order_items FROM @DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST/order_items/",
    "COPY INTO DINEFLOW.RAW.reviews     FROM @DINEFLOW.RAW.DINEFLOW_RAW_STAGE_TEST/reviews/",
]

with DAG(
    dag_id="dineflow_batch",
    start_date=datetime(2024, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,      # two runs at once would write to the same tables
    tags=["dineflow", "batch", "dbt"],
    doc_md=__doc__
) as dag:

    if DB_TARGET == "snowflake":
        reload_raw = SQLExecuteQueryOperator(
            task_id = "reload_raw",
            conn_id = "snowflake_default",
            sql = COPY_RAW,
            split_statements = True,
            autocommit = True
        )
    else:
        reload_raw = BashOperator(
            task_id = "reload_raw",
            bash_command = "python /opt/airflow/postgres/load_raw.py",
            retries = 2,
            retry_delay = timedelta(minutes=1)
        )

    dbt_build_code = BashOperator(
        task_id = "dbt_build_code",
        bash_command = f"{DBT} build --exclude tag:ai --project-dir {DBT_PROJECT} --profiles-dir {DBT_PROJECT}"
    )

    enrich_reviews = BashOperator(
        task_id = "enrich_reviews",
        bash_command = "python /opt/airflow/ai/enrich_reviews.py"
    )

    dbt_build_ai = BashOperator(
        task_id = "dbt_build_ai",
        bash_command = f"{DBT} build --select tag:ai --project-dir {DBT_PROJECT} --profiles-dir {DBT_PROJECT}"
    )

    reload_raw >> dbt_build_code >> enrich_reviews >> dbt_build_ai
