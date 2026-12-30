"""One place to connect to the warehouse. DB_TARGET picks postgres (local) or snowflake."""
import os

from dotenv import load_dotenv

load_dotenv()

DB_TARGET = os.getenv("DB_TARGET", "postgres")


def get_connection():
    if DB_TARGET == "snowflake":
        import snowflake.connector

        # Key-pair login when a key file is given, otherwise a password
        key_file = os.getenv("SNOWFLAKE_PRIVATE_KEY_FILE")
        if key_file:
            login = {
                "private_key_file": key_file,
                "private_key_file_pwd": os.getenv("SNOWFLAKE_RSA_KEY_PASSPHRASE"),
            }
        else:
            login = {"password": os.getenv("SNOWFLAKE_PASSWORD")}

        return snowflake.connector.connect(
            account=os.getenv("SNOWFLAKE_ACCOUNT"),
            user=os.getenv("SNOWFLAKE_USER"),
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
            database=os.getenv("SNOWFLAKE_DATABASE"),
            schema=os.getenv("SNOWFLAKE_SCHEMA"),
            role="DBT_ROLE",
            **login,
        )

    import psycopg2

    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5433"),
        dbname=os.getenv("POSTGRES_DB", "dineflow"),
        user=os.getenv("POSTGRES_USER", "dineflow"),
        password=os.getenv("POSTGRES_PASSWORD") or "dineflow",
    )
