from datetime import datetime

from airflow import DAG
from airflow.operators.bash import BashOperator


default_args = {
    "owner": "Bishwas",
    "retries": 1,
}


with DAG(
    dag_id="housing_mlops_pipeline",
    description="ETL and model training pipeline for California housing prediction",
    default_args=default_args,
    start_date=datetime(2026, 6, 11),
    schedule_interval=None,
    catchup=False,
    tags=["mlops", "housing", "airflow"],
) as dag:

    load_raw = BashOperator(
        task_id="load_raw_to_columnstore",
        bash_command="python /opt/airflow/scripts/load_raw.py",
    )

    validate_data = BashOperator(
        task_id="validate_data_with_great_expectations",
        bash_command="python /opt/airflow/scripts/validate_data.py",
    )

    transform_data = BashOperator(
        task_id="transform_and_load_processed_data",
        bash_command="python /opt/airflow/scripts/transform_data.py",
    )

    train_models = BashOperator(
        task_id="train_models_and_log_to_mlflow",
        bash_command="python /opt/airflow/scripts/train_models.py",
    )

    load_raw >> validate_data >> transform_data >> train_models
