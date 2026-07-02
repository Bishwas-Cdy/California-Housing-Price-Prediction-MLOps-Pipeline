#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

PROJECT_NAME="California Housing MLOps Project"
DB_NAME="housing_mlops"
DB_USER="admin"
DB_PASSWORD="C0lumnStore!"

COLUMNSTORE_CONTAINER="columnstore"
AIRFLOW_SCHEDULER_CONTAINER="airflow_scheduler"
AIRFLOW_WEBSERVER_CONTAINER="airflow_webserver"
AIRFLOW_WORKER_CONTAINER="airflow_worker"
FASTAPI_CONTAINER="fastapi"

if docker info >/dev/null 2>&1; then
  DOCKER=(docker)
else
  DOCKER=(sudo docker)
fi

run_docker() {
  "${DOCKER[@]}" "$@"
}

wait_for_container() {
  local container_name="$1"
  local timeout_seconds="${2:-180}"
  local elapsed=0

  echo "Waiting for ${container_name} to be running..."
  until [ "$(run_docker inspect -f '{{.State.Running}}' "${container_name}" 2>/dev/null || true)" = "true" ]; do
    if [ "${elapsed}" -ge "${timeout_seconds}" ]; then
      echo "Timed out waiting for ${container_name}."
      exit 1
    fi

    sleep 5
    elapsed=$((elapsed + 5))
  done
}

wait_for_columnstore() {
  local timeout_seconds="${1:-240}"
  local elapsed=0

  echo "Waiting for ColumnStore to accept SQL connections..."
  until run_docker exec "${COLUMNSTORE_CONTAINER}" mariadb -u root -e "SELECT 1;" >/dev/null 2>&1; do
    if [ "${elapsed}" -ge "${timeout_seconds}" ]; then
      echo "Timed out waiting for ColumnStore SQL connections."
      exit 1
    fi

    sleep 5
    elapsed=$((elapsed + 5))
  done
}

echo "========================================"
echo "Starting ${PROJECT_NAME}"
echo "========================================"

echo "Setting AIRFLOW_UID..."
echo "AIRFLOW_UID=$(id -u)" > .env

echo "Creating required local folders..."
mkdir -p airflow/config airflow/dags airflow/logs airflow/plugins data/processed data/raw mlflow/artifacts models reports/monitoring

echo "Stopping old containers and removing old Docker volumes..."
run_docker compose down -v || true

echo "Building and starting containers..."
run_docker compose up -d --build

wait_for_container "${COLUMNSTORE_CONTAINER}" 240

echo "Provisioning ColumnStore..."
sleep 30
run_docker exec -i "${COLUMNSTORE_CONTAINER}" provision mcs1 || true

echo "Restarting ColumnStore..."
run_docker restart "${COLUMNSTORE_CONTAINER}"
wait_for_container "${COLUMNSTORE_CONTAINER}" 180
wait_for_columnstore 300

echo "Creating database and tables..."
run_docker exec -i "${COLUMNSTORE_CONTAINER}" mariadb -u root <<SQL
CREATE USER IF NOT EXISTS '${DB_USER}'@'%' IDENTIFIED BY '${DB_PASSWORD}';
GRANT ALL PRIVILEGES ON *.* TO '${DB_USER}'@'%' WITH GRANT OPTION;
FLUSH PRIVILEGES;

CREATE DATABASE IF NOT EXISTS ${DB_NAME};
USE ${DB_NAME};

DROP TABLE IF EXISTS model_predictions;
DROP TABLE IF EXISTS housing_processed;
DROP TABLE IF EXISTS housing_raw;

CREATE TABLE housing_raw (
  longitude DOUBLE,
  latitude DOUBLE,
  housing_median_age DOUBLE,
  total_rooms DOUBLE,
  total_bedrooms DOUBLE,
  population DOUBLE,
  households DOUBLE,
  median_income DOUBLE,
  median_house_value DOUBLE,
  ocean_proximity VARCHAR(50),
  ingested_at DATETIME
) ENGINE=Columnstore;

CREATE TABLE housing_processed (
  longitude DOUBLE,
  latitude DOUBLE,
  housing_median_age DOUBLE,
  total_rooms DOUBLE,
  total_bedrooms DOUBLE,
  population DOUBLE,
  households DOUBLE,
  median_income DOUBLE,
  median_house_value DOUBLE,
  ocean_proximity VARCHAR(50),
  rooms_per_household DOUBLE,
  bedrooms_per_room DOUBLE,
  population_per_household DOUBLE,
  processed_at DATETIME
) ENGINE=Columnstore;

CREATE TABLE model_predictions (
  prediction_id BIGINT,
  longitude DOUBLE,
  latitude DOUBLE,
  housing_median_age DOUBLE,
  total_rooms DOUBLE,
  total_bedrooms DOUBLE,
  population DOUBLE,
  households DOUBLE,
  median_income DOUBLE,
  ocean_proximity VARCHAR(50),
  predicted_median_house_value DOUBLE,
  model_name VARCHAR(100),
  prediction_time DATETIME
) ENGINE=Columnstore;
SQL

echo "Restarting Airflow services..."
run_docker restart \
  "${AIRFLOW_SCHEDULER_CONTAINER}" \
  "${AIRFLOW_WEBSERVER_CONTAINER}" \
  "${AIRFLOW_WORKER_CONTAINER}"

wait_for_container "${AIRFLOW_SCHEDULER_CONTAINER}" 180
wait_for_container "${AIRFLOW_WEBSERVER_CONTAINER}" 180
wait_for_container "${AIRFLOW_WORKER_CONTAINER}" 180

echo "Giving Airflow a few seconds to settle..."
sleep 20

echo "Running pipeline scripts..."
run_docker exec -i "${AIRFLOW_WORKER_CONTAINER}" python /opt/airflow/scripts/load_raw.py
run_docker exec -i "${AIRFLOW_WORKER_CONTAINER}" python /opt/airflow/scripts/validate_data.py
run_docker exec -i "${AIRFLOW_WORKER_CONTAINER}" python /opt/airflow/scripts/transform_data.py
run_docker exec -i "${AIRFLOW_WORKER_CONTAINER}" python /opt/airflow/scripts/train_models.py

echo "Generating monitoring reports..."
run_docker exec -i "${AIRFLOW_WORKER_CONTAINER}" python /opt/airflow/scripts/monitor_model.py || true

echo "Restarting FastAPI..."
run_docker restart "${FASTAPI_CONTAINER}"
wait_for_container "${FASTAPI_CONTAINER}" 120

echo ""
echo "========================================"
echo "Setup Complete!"
echo "========================================"
echo "Airflow    : http://localhost:8081"
echo "MLflow     : http://localhost:5000"
echo "FastAPI    : http://localhost:8000/docs"
echo "phpMyAdmin : http://localhost:8080"
echo ""
echo "Airflow login: airflow / airflow"
echo "Database     : ${DB_NAME}"
echo "DB login     : ${DB_USER} / ${DB_PASSWORD}"
echo "========================================"
