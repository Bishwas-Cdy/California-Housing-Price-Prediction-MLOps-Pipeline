import joblib
import pandas as pd

from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, RegressionPreset

from utils import get_columnstore_engine


PROCESSED_TABLE = "housing_processed"
MODEL_PATH = "/opt/airflow/models/best_model.pkl"

DRIFT_REPORT_PATH = "/opt/airflow/reports/monitoring/housing_drift_report.html"
PERFORMANCE_REPORT_PATH = "/opt/airflow/reports/monitoring/housing_performance_report.html"


def monitor_model():
    engine = get_columnstore_engine()

    df = pd.read_sql(
        f"SELECT * FROM {PROCESSED_TABLE}",
        con=engine,
    )

    df = df.drop(columns=["processed_at"])

    reference_data = df.iloc[:10000].copy()
    current_data = df.iloc[10000:].copy()

    model = joblib.load(MODEL_PATH)

    target_col = "median_house_value"

    X_reference = reference_data.drop(columns=[target_col])
    X_current = current_data.drop(columns=[target_col])

    reference_data["prediction"] = model.predict(X_reference)
    current_data["prediction"] = model.predict(X_current)

    # Evidently RegressionPreset expects columns named target and prediction
    reference_data = reference_data.rename(columns={"median_house_value": "target"})
    current_data = current_data.rename(columns={"median_house_value": "target"})

    # Simulate slight current data drift for demonstration
    current_data["median_income"] = current_data["median_income"] * 1.05

    drift_report = Report([
        DataDriftPreset(),
    ])

    drift_report.run(
        reference_data=reference_data,
        current_data=current_data,
    )

    drift_report.save_html(DRIFT_REPORT_PATH)

    performance_report = Report([
        RegressionPreset(),
    ])

    performance_report.run(
        reference_data=reference_data,
        current_data=current_data,
    )

    performance_report.save_html(PERFORMANCE_REPORT_PATH)

    print("Monitoring reports generated:")
    print(DRIFT_REPORT_PATH)
    print(PERFORMANCE_REPORT_PATH)


if __name__ == "__main__":
    monitor_model()
