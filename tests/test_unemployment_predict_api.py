from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.mlops.api import router

URL = "/api/ml/chomage/predict"


def client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_predict_returns_next_quarter_and_traceability():
    response = client().post(URL, json={"observed_quarter": "2025-10-01", "observed_rate_pct": 12.9})
    assert response.status_code == 200
    body = response.json()
    assert body["forecast_quarter"] == "2026-01-01"
    assert body["forecast_rate_pct"] == 12.9
    assert body["model"] == "naive_last_observation"
    assert body["experimental"] is True
    assert len(body["benchmark_dataset_sha256"]) == 64
    assert body["benchmark_mlflow_run_id"]


def test_predict_rejects_a_rate_above_100():
    response = client().post(URL, json={"observed_quarter": "2025-10-01", "observed_rate_pct": 150})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "observed_rate_pct"]


def test_predict_rejects_a_date_that_is_not_a_quarter_start():
    response = client().post(URL, json={"observed_quarter": "2025-10-15", "observed_rate_pct": 12.9})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "observed_quarter"]
