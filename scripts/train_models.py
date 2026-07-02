import joblib
import mlflow
import numpy as np
import pandas as pd

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from utils import get_columnstore_engine, get_redis_client


PROCESSED_TABLE = "housing_processed"
TARGET_COL = "median_house_value"
MODEL_PATH = "/opt/airflow/models/best_model.pkl"


def evaluate_model(model, X_test, y_test):
    predictions = model.predict(X_test)

    rmse = np.sqrt(mean_squared_error(y_test, predictions))
    mae = mean_absolute_error(y_test, predictions)
    r2 = r2_score(y_test, predictions)

    return rmse, mae, r2


def train_models():
    redis_client = get_redis_client()

    transform_status = redis_client.get("transform_status")
    if transform_status != "PASS":
        raise Exception(f"Cannot train. Transform status is {transform_status}")

    engine = get_columnstore_engine()

    df = pd.read_sql(
        f"SELECT * FROM {PROCESSED_TABLE}",
        con=engine,
    )

    print(f"Rows loaded for training: {len(df)}")

    X = df.drop(columns=[TARGET_COL, "processed_at"])
    y = df[TARGET_COL]

    categorical_features = ["ocean_proximity"]
    numeric_features = [
        col for col in X.columns if col not in categorical_features
    ]

    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore")),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, numeric_features),
            ("cat", categorical_pipeline, categorical_features),
        ]
    )

    models = {
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(
            n_estimators=100,
            random_state=42,
            n_jobs=-1,
        ),
        "hist_gradient_boosting": HistGradientBoostingRegressor(
            learning_rate=0.1,
            l2_regularization=0.1,
            max_leaf_nodes=63,
            min_samples_leaf=20,
            max_depth=None,
            random_state=42,
        ),
    }

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.2,
        random_state=42,
    )

    mlflow.set_tracking_uri("http://mlflow:5000")
    mlflow.set_experiment("california_housing_prediction")

    best_model = None
    best_model_name = None
    best_rmse = float("inf")
    best_metrics = {}

    for model_name, model in models.items():
        print(f"Training {model_name}...")

        pipeline = Pipeline(
            steps=[
                ("preprocessor", preprocessor),
                ("model", model),
            ]
        )

        with mlflow.start_run(run_name=model_name):
            pipeline.fit(X_train, y_train)

            rmse, mae, r2 = evaluate_model(pipeline, X_test, y_test)

            mlflow.log_param("model_name", model_name)
            mlflow.log_metric("rmse", rmse)
            mlflow.log_metric("mae", mae)
            mlflow.log_metric("r2", r2)

            print(f"{model_name} RMSE: {rmse:.3f}")
            print(f"{model_name} MAE : {mae:.3f}")
            print(f"{model_name} R2  : {r2:.3f}")

            if rmse < best_rmse:
                best_rmse = rmse
                best_model = pipeline
                best_model_name = model_name
                best_metrics = {
                    "rmse": rmse,
                    "mae": mae,
                    "r2": r2,
                }

    joblib.dump(best_model, MODEL_PATH)

    redis_client.set("training_status", "PASS")
    redis_client.set("best_model_name", best_model_name)
    redis_client.set("best_model_rmse", str(best_metrics["rmse"]))
    redis_client.set("best_model_mae", str(best_metrics["mae"]))
    redis_client.set("best_model_r2", str(best_metrics["r2"]))
    redis_client.set("best_model_path", MODEL_PATH)

    print("Training complete.")
    print(f"Best model: {best_model_name}")
    print(f"Best RMSE: {best_metrics['rmse']:.3f}")
    print(f"Best MAE : {best_metrics['mae']:.3f}")
    print(f"Best R2  : {best_metrics['r2']:.3f}")
    print(f"Best model saved to {MODEL_PATH}")


if __name__ == "__main__":
    train_models()
