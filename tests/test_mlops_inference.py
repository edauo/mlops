import csv
import hashlib
import json
from types import SimpleNamespace

import joblib
import pytest
from fastapi import HTTPException
from pydantic import SecretStr, ValidationError

from app.main import create_app
from app.ml_contract import GOLD_FACT_SHA256
from app.ml_contract.core import sha256_file
from app.mlops.automl_data import prepare_chronological_splits
from app.mlops.explainability import permutation_importance_mae, ridge_coefficients
from app.mlops.inference import ForecastRequest, HistoryPoint, load_verified_forecaster
from app.mlops.monitoring import population_stability_index


class StubForecaster:
    model_version = "test-1"

    def forecast(self, history, horizon):
        return [12.5] * horizon


def app_with_model():
    application = create_app()
    application.state.settings.ml_api_key = SecretStr("local-test-key")
    application.state.forecaster = StubForecaster()
    return application


def valid_payload():
    return {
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


def test_forecast_requires_key_and_returns_contract_output():
    from app.mlops.inference import _require_api_key, forecast

    application = app_with_model()
    request = SimpleNamespace(app=application)
    with pytest.raises(HTTPException) as unauthorized:
        _require_api_key(request, "wrong-key")
    assert unauthorized.value.status_code == 401

    response = forecast(ForecastRequest(**valid_payload()), request, _authenticated=None)
    assert response.model_dump()["predictions"] == [
        {"target_period": "2024-04", "prediction": 12.5},
        {"target_period": "2024-05", "prediction": 12.5},
    ]


def test_forecast_rejects_version_mismatch_and_malformed_history():
    application = app_with_model()
    payload = valid_payload()
    payload["model_version"] = "old-version"
    from app.mlops.inference import forecast

    with pytest.raises(HTTPException) as version_error:
        forecast(ForecastRequest(**payload), SimpleNamespace(app=application), _authenticated=None)
    assert version_error.value.status_code == 409

    with pytest.raises(ValidationError):
        ForecastRequest(**{
            **valid_payload(),
            "history": [
                {"period_key": "2024-01", "value": 1},
                {"period_key": "2024-03", "value": 2},
            ],
        })
    with pytest.raises(ValidationError):
        HistoryPoint(period_key="2024-01", value=float("inf"))


def test_inference_readiness_is_fail_closed_without_model_or_key():
    from app.mlops.inference import inference_ready

    application = create_app()
    with pytest.raises(HTTPException) as not_ready:
        inference_ready(SimpleNamespace(app=application))
    assert not_ready.value.status_code == 503


def test_input_drift_monitoring_is_label_free_and_validates_inputs():
    stable = population_stability_index([1, 2, 3, 4, 5], [1, 2, 3, 4, 5])
    shifted = population_stability_index([1, 2, 3, 4, 5], [20, 21, 22, 23, 24])
    assert stable["drift_alert"] is False
    assert shifted["drift_alert"] is True
    assert "accuracy" not in shifted
    with pytest.raises(ValueError, match="finite"):
        population_stability_index([1, float("nan")], [1, 2])


def test_xai_helpers_are_reproducible_and_non_causal():
    class RidgeFixture:
        coef_ = [2.0, -1.0]
        intercept_ = 0.5

    explanation = ridge_coefficients(RidgeFixture(), ["lag_1", "lag_12"])
    assert explanation["features"][0]["coefficient"] == 2.0
    assert "not causal" in explanation["feature_space"]

    data = [[1.0, 0.0], [2.0, 0.0], [3.0, 0.0], [4.0, 0.0]]
    target = [2.0, 4.0, 6.0, 8.0]
    def predict(rows):
        return [2.0 * row[0] for row in rows]
    first = permutation_importance_mae(predict, data, target, ["signal", "constant"], seed=7)
    second = permutation_importance_mae(predict, data, target, ["signal", "constant"], seed=7)
    assert first == second
    assert first["features"][0]["feature"] == "signal"


def test_automl_preparation_is_gold_gated_and_chronological(tmp_path):
    data_root = tmp_path / "data" / "ml"
    data_root.mkdir(parents=True)
    dataset = data_root / "lagged_cpi.csv"
    rows = []
    for idx in range(30):
        year, month = 2020 + idx // 12, idx % 12 + 1
        period = f"{year:04d}-{month:02d}"
        rows.append({"period": period, "target": str(idx + 1), "lag_1": str(idx)})
    with dataset.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["period", "target", "lag_1"])
        writer.writeheader()
        writer.writerows(rows)
    manifest = {
        "source_provider": "data.gov.ma", "gold_sha256": GOLD_FACT_SHA256,
        "dataset_sha256": sha256_file(dataset), "period_column": "period",
        "target_column": "target", "feature_columns": ["lag_1"], "frequency": "monthly",
    }
    manifest_path = data_root / "lagged_cpi.manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    output = tmp_path / "work" / "automl"
    report = prepare_chronological_splits(
        dataset, manifest_path, output, allowed_data_root=data_root
    )
    assert report["training_performed"] is False
    assert report["partitions"]["train"]["end"] < report["partitions"]["validation"]["start"]
    assert report["partitions"]["validation"]["end"] < report["partitions"]["test"]["start"]

    manifest["source_provider"] = "example.org"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="data.gov.ma"):
        prepare_chronological_splits(dataset, manifest_path, output, allowed_data_root=data_root)


def test_model_package_requires_approval_signature_and_matching_checksum(tmp_path):
    package = tmp_path / "model-package"
    package.mkdir()
    model_path = package / "model.joblib"
    joblib.dump(StubForecaster(), model_path)
    required = ["series_id", "forecast_origin", "horizon", "frequency", "unit", "history", "model_version"]
    (package / "signature.json").write_text(json.dumps({
        "model_version": "test-1", "series_id": "series-12345678",
        "frequency": "monthly", "unit": "percent", "inputs": required,
        "outputs": ["predictions"],
    }), encoding="utf-8")
    (package / "input_example.json").write_text(
        json.dumps({name: None for name in required}), encoding="utf-8"
    )
    (package / "model_card.md").write_text("test fixture only", encoding="utf-8")
    (package / "environment.txt").write_text("fixture", encoding="utf-8")
    (package / "manifest.json").write_text(json.dumps({
        "promotion_status": "approved",
        "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "git_commit": "a" * 40, "dvc_version": "3.67.1", "dataset_sha256": "b" * 64,
        "mlflow_run_id": "run-fixture", "train_period_start": "2020-01",
        "train_period_end": "2022-12", "test_period_start": "2023-01",
        "test_period_end": "2023-12", "evaluation_report_sha256": "c" * 64,
        "machine_id": "fixture-machine", "hyperparameters": {"alpha": 0.1},
        "promotion_evidence": "reports/evaluation.json",
    }), encoding="utf-8")

    loaded = load_verified_forecaster(package)
    assert loaded.model_version == "test-1"
    assert loaded.series_id == "series-12345678"

    model_path.write_bytes(model_path.read_bytes() + b"tamper")
    with pytest.raises(ValueError, match="checksum"):
        load_verified_forecaster(package)
