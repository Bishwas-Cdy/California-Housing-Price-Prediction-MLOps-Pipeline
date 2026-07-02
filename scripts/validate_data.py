from datetime import datetime

import great_expectations as gx
import pandas as pd

from utils import get_columnstore_engine, get_redis_client


TABLE_NAME = "housing_raw"


def validate_data():
    engine = get_columnstore_engine()
    redis_client = get_redis_client()

    df = pd.read_sql(f"SELECT * FROM {TABLE_NAME}", con=engine)
    print(f"Rows loaded for validation: {len(df)}")

    context = gx.get_context()

    suffix = datetime.now().strftime("%Y%m%d%H%M%S")

    data_source = context.data_sources.add_pandas(
        name=f"housing_pandas_{suffix}"
    )

    data_asset = data_source.add_dataframe_asset(
        name=f"housing_raw_asset_{suffix}"
    )

    batch_definition = data_asset.add_batch_definition_whole_dataframe(
        name=f"housing_raw_batch_{suffix}"
    )

    suite = gx.ExpectationSuite(name=f"housing_raw_suite_{suffix}")

    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToNotBeNull(column="longitude")
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToNotBeNull(column="latitude")
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToNotBeNull(column="median_house_value")
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="median_income",
            min_value=0,
        )
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="total_rooms",
            min_value=0,
        )
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="population",
            min_value=0,
        )
    )
    suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeInSet(
            column="ocean_proximity",
            value_set=[
                "<1H OCEAN",
                "INLAND",
                "ISLAND",
                "NEAR BAY",
                "NEAR OCEAN",
            ],
        )
    )

    suite = context.suites.add(suite)

    validation_definition = gx.ValidationDefinition(
        name=f"housing_raw_validation_{suffix}",
        data=batch_definition,
        suite=suite,
    )

    validation_definition = context.validation_definitions.add(
        validation_definition
    )

    result = validation_definition.run(
        batch_parameters={"dataframe": df}
    )

    validation_passed = bool(result.success)
    missing_bedrooms = int(df["total_bedrooms"].isna().sum())

    redis_client.set("validation_status", "PASS" if validation_passed else "FAIL")
    redis_client.set("validation_row_count", str(len(df)))
    redis_client.set("validation_missing_total_bedrooms", str(missing_bedrooms))

    print(f"Validation passed: {validation_passed}")
    print(f"Missing total_bedrooms: {missing_bedrooms}")

    if not validation_passed:
        raise Exception("Data validation failed")

    print("Validation completed successfully.")


if __name__ == "__main__":
    validate_data()
