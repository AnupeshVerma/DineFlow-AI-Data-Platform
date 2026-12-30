"""One place to connect to Snowflake, shared by all AI scripts."""
import os

import snowflake.connector
from dotenv import load_dotenv

load_dotenv()


def get_connection():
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
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "DINEFLOW_WH"),
        database=os.getenv("SNOWFLAKE_DATABASE", "DINEFLOW"),
        schema=os.getenv("SNOWFLAKE_SCHEMA", "RAW"),
        role="DBT_ROLE",
        **login,
    )
