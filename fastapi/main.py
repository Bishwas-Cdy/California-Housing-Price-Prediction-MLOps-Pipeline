from datetime import datetime

import joblib
import pandas as pd

from fastapi import FastAPI
from pydantic import BaseModel
from sqlalchemy import create_engine


MODEL_PATH = "/app/models/best_model.pkl"
MODEL_NAME = "hist_gradient_boosting"

app = FastAPI(title="California Housing Price Prediction API")

model = joblib.load(MODEL_PATH)


def get_columnstore_engine():
    username = "admin"
    password = "C0lumnStore!"
    host = "columnstore"
    port = 3306
    database = "housing_mlops"

    return create_engine(
        f"mysql+pymysql://{username}:{password}@{host}:{port}/{database}"
    )


class HousingInput(BaseModel):
    longitude: float
    latitude: float
    housing_median_age: float
    total_rooms: float
    total_bedrooms: float
    population: float
    households: float
    median_income: float
    ocean_proximity: str


@app.get("/")
def home():
    return {"message": "California Housing MLOps API is running"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/predict")
def predict(data: HousingInput):
    input_dict = data.model_dump()

    input_dict["rooms_per_household"] = (
        input_dict["total_rooms"] / input_dict["households"]
    )
    input_dict["bedrooms_per_room"] = (
        input_dict["total_bedrooms"] / input_dict["total_rooms"]
    )
    input_dict["population_per_household"] = (
        input_dict["population"] / input_dict["households"]
    )

    input_df = pd.DataFrame([input_dict])
    prediction = round(float(model.predict(input_df)[0]), 2)

    prediction_record = pd.DataFrame(
        [
            {
                "prediction_id": int(datetime.now().timestamp() * 1000),
                "longitude": data.longitude,
                "latitude": data.latitude,
                "housing_median_age": data.housing_median_age,
                "total_rooms": data.total_rooms,
                "total_bedrooms": data.total_bedrooms,
                "population": data.population,
                "households": data.households,
                "median_income": data.median_income,
                "ocean_proximity": data.ocean_proximity,
                "predicted_median_house_value": prediction,
                "model_name": MODEL_NAME,
                "prediction_time": datetime.now(),
            }
        ]
    )

    engine = get_columnstore_engine()
    prediction_record.to_sql(
        "model_predictions",
        con=engine,
        if_exists="append",
        index=False,
    )

    return {
        "predicted_median_house_value": prediction,
        "model_name": MODEL_NAME,
        "saved_to_database": True,
    }
