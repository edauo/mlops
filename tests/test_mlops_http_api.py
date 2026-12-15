from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.mlops.inference import router


class StubForecaster:
    model_version = "test-1"
    series_id = "series-12345678"
    frequency = "monthly"
    unit = "percent"

    def forecast(self, history, horizon):
        return [12.5] * horizon


def test_inference_api_http_auth_validation_and_prediction_contract():
    app = FastAPI()
    app.state.settings = SimpleNamespace(ml_api_key=SecretStr("test-only-key"))
    app.state.forecaster = StubForecaster()
    app.include_router(router)
    payload = {
        "series_id": "series-12345678",
        "forecast_origin": "2024-03",
        "horizon": 2,
        "frequency": "monthly",
        "unit": "percent",
        "model_version": "test-1",
        "history": [
            {"period_key": "2024-01", "value": 1.1},
            {"period_key": "2024-02", "value": 1.2},
        ],
    }

    with TestClient(app) as client:
        assert client.get("/api/ml/ready").status_code == 200
        assert client.post("/api/ml/forecast", json=payload).status_code == 401
        assert client.post(
            "/api/ml/forecast", json={**payload, "horizon": 13},
            headers={"X-API-Key": "test-only-key"},
        ).status_code == 422
        response = client.post(
            "/api/ml/forecast", json=payload,
            headers={"X-API-Key": "test-only-key"},
        )
        assert response.status_code == 200
        assert response.json()["predictions"] == [
            {"target_period": "2024-04", "prediction": 12.5},
            {"target_period": "2024-05", "prediction": 12.5},
        ]
