# California Housing MLOps Project

End-to-end MLOps project for training and serving a California housing price prediction model.

The stack runs with Docker Compose and includes Airflow for orchestration, MariaDB ColumnStore for storage, Redis for pipeline state, MLflow for experiment tracking, and FastAPI for model serving.

## What is included

- Raw data loading from `data/raw/housing.csv`
- Data validation with Great Expectations
- Feature engineering and processed table creation
- Model training with scikit-learn
- Experiment logging in MLflow
- Monitoring report generation with Evidently
- Prediction API with FastAPI
- One-command project setup through `setup_project.sh`

## Project structure

```text
.
|-- airflow/
|   |-- dags/
|   `-- Dockerfile
|-- data/
|   `-- raw/
|-- fastapi/
|   |-- Dockerfile
|   `-- main.py
|-- models/
|-- reports/
|-- scripts/
|-- docker-compose.yml
`-- setup_project.sh
```

## Requirements

- Docker
- Docker Compose
- Linux or WSL recommended

The setup script uses `docker` directly when available. If Docker needs root permission on the machine, it falls back to `sudo docker`.

## Quick start

Run this from the project root:

```bash
./setup_project.sh
```

The script will:

1. Create the `.env` file with the correct `AIRFLOW_UID`
2. Stop old containers and remove old volumes
3. Build and start all services
4. Provision ColumnStore
5. Create the database and required tables
6. Run the pipeline scripts
7. Generate monitoring reports
8. Restart the FastAPI service

This command resets Docker volumes for the project, so existing local database data will be removed.

## Services

| Service | URL |
| --- | --- |
| Airflow | http://localhost:8081 |
| MLflow | http://localhost:5000 |
| FastAPI docs | http://localhost:8000/docs |
| phpMyAdmin | http://localhost:8080 |

Airflow login:

```text
username: airflow
password: airflow
```

Database login:

```text
database: housing_mlops
username: admin
password: C0lumnStore!
```

## Pipeline steps

The Airflow DAG is defined in `airflow/dags/housing_mlops_pipeline.py`.

It runs these scripts in order:

```text
scripts/load_raw.py
scripts/validate_data.py
scripts/transform_data.py
scripts/train_models.py
```

The setup script also runs:

```text
scripts/monitor_model.py
```

## API

After setup, open:

```text
http://localhost:8000/docs
```

Use the `/predict` endpoint with housing features such as longitude, latitude, rooms, bedrooms, population, income, and ocean proximity. Predictions are stored in the `model_predictions` table.

## Useful commands

Start services:

```bash
docker compose up -d
```

Stop services:

```bash
docker compose down
```

Stop services and remove volumes:

```bash
docker compose down -v
```

View logs:

```bash
docker compose logs -f
```

Run the training script manually:

```bash
docker exec -i airflow_worker python /opt/airflow/scripts/train_models.py
```

## Notes

- Generated logs, MLflow artifacts, model files, reports, and local environment files are ignored by Git.
- The raw dataset is kept in the repository so the project can run after cloning.
- If ports `8081`, `5000`, `8000`, or `8080` are already in use, update the port mappings in `docker-compose.yml`.
