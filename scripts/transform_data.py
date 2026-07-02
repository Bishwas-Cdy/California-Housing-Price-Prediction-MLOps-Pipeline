from datetime import datetime

import pandas as pd

from utils import get_columnstore_engine, get_redis_client


RAW_TABLE = "housing_raw"
PROCESSED_TABLE = "housing_processed"


def transform_data():
    redis_client = get_redis_client()

    validation_status = redis_client.get("validation_status")

    if validation_status != "PASS":
        raise Exception(
            f"Cannot transform data. Validation status is {validation_status}"
        )

    print("Validation passed. Starting transformation...")

    engine = get_columnstore_engine()

    df = pd.read_sql(
        f"SELECT * FROM {RAW_TABLE}",
        con=engine,
    )

    print(f"Rows loaded from raw table: {len(df)}")

    missing_before = int(df["total_bedrooms"].isna().sum())

    bedroom_median = df["total_bedrooms"].median()
    df["total_bedrooms"] = df["total_bedrooms"].fillna(bedroom_median)

    missing_after = int(df["total_bedrooms"].isna().sum())

    df["rooms_per_household"] = df["total_rooms"] / df["households"]
    df["bedrooms_per_room"] = df["total_bedrooms"] / df["total_rooms"]
    df["population_per_household"] = df["population"] / df["households"]

    df["processed_at"] = datetime.now()

    df = df[
        [
            "longitude",
            "latitude",
            "housing_median_age",
            "total_rooms",
            "total_bedrooms",
            "population",
            "households",
            "median_income",
            "median_house_value",
            "ocean_proximity",
            "rooms_per_household",
            "bedrooms_per_room",
            "population_per_household",
            "processed_at",
        ]
    ]

    print("Clearing old processed data...")
    with engine.connect() as conn:
        conn.execute(f"TRUNCATE TABLE {PROCESSED_TABLE}")

    print("Loading processed data into ColumnStore...")
    df.to_sql(
        PROCESSED_TABLE,
        con=engine,
        if_exists="append",
        index=False,
        chunksize=1000,
    )

    redis_client.set("transform_status", "PASS")
    redis_client.set("processed_row_count", str(len(df)))
    redis_client.set("missing_total_bedrooms_before", str(missing_before))
    redis_client.set("missing_total_bedrooms_after", str(missing_after))
    redis_client.set("bedroom_median_used", str(bedroom_median))

    print(f"Transformation completed. Rows loaded: {len(df)}")
    print(f"Missing total_bedrooms before: {missing_before}")
    print(f"Missing total_bedrooms after: {missing_after}")


if __name__ == "__main__":
    transform_data()
