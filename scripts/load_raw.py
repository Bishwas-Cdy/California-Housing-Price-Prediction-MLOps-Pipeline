from datetime import datetime
import pandas as pd
from utils import get_columnstore_engine, get_redis_client


RAW_DATA_PATH = "/opt/airflow/data/raw/housing.csv"
TABLE_NAME = "housing_raw"


def load_raw_data():
    print("Reading raw dataset...")
    df = pd.read_csv(RAW_DATA_PATH)

    print(f"Rows loaded from CSV: {len(df)}")

    df["ingested_at"] = datetime.now()

    engine = get_columnstore_engine()

    print("Clearing old raw data...")
    with engine.connect() as conn:
        conn.execute(f"TRUNCATE TABLE {TABLE_NAME}")

    print("Loading raw data into ColumnStore...")
    df.to_sql(
        TABLE_NAME,
        con=engine,
        if_exists="append",
        index=False,
        chunksize=1000,
    )

    print(f"Successfully loaded {len(df)} rows into {TABLE_NAME}")
    redis_client = get_redis_client()

    redis_client.set("raw_data_loaded", "true")
    redis_client.set("raw_row_count", str(len(df)))
    redis_client.set("raw_table", TABLE_NAME)
    redis_client.set("raw_data_path", RAW_DATA_PATH)

    print("Redis metadata updated.")

if __name__ == "__main__":
    load_raw_data()
