import json

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.mlops.assessment import assess_records


POLICY = {
    "forecast_min_periods_for_temporal_split": 3,
    "exploration_min_entities": 30,
    "exploration_min_features": 2,
}


def rows_fixture(periods=("2022-01-01",)):
    rows = []
    for dimension, count in (("region", 12), ("sector", 10)):
        for index in range(count):
            for period in periods:
                rows.append({
                    "indicator_code": "cnss_declarants", "grain": "year", "starts_on": period,
                    "region_code": f"r{index}" if dimension == "region" else "",
                    "sector_code": f"s{index}" if dimension == "sector" else "",
                    "status": "observed", "value": str(100 + index),
                    "catalog_url": "https://www.data.gov.ma/dataset/example",
                    "resource_url": "https://www.data.gov.ma/resource/example",
                    "dataset_version_id": "1", "sha256": "a" * 64,
                    "transform_version": "test", "quality_status": "PASS",
                })
    return rows


def test_real_shape_is_a_no_go_and_preserves_marginal_dimensions():
    report = assess_records(rows_fixture(), POLICY)
    assert report["decision"] == "NO_GO_MODEL_TRAINING"
    assert report["model_candidate"] is None
    assert report["data"]["rows"] == 22
    assert report["data"]["max_periods_per_series"] == 1
    assert report["data"]["dimensions"]["region"]["entities"] == 12
    assert report["data"]["dimensions"]["sector"]["entities"] == 10
    assert report["candidate_tasks"][0]["status"] == "blocked"
    assert "variable cible" in report["candidate_tasks"][1]["reason"]


def test_source_policy_rejects_non_data_gov_ma_urls():
    records = rows_fixture()
    records[0]["resource_url"] = "https://example.org/data.csv"
    with pytest.raises(ValueError, match="Source externe non autorisée"):
        assess_records(records, POLICY)
    records[0]["resource_url"] = "http://www.data.gov.ma/data.csv"
    with pytest.raises(ValueError, match="Source externe non autorisée"):
        assess_records(records, POLICY)


def test_no_synthetic_data_used_and_missing_rows_fail_readiness():
    records = rows_fixture()
    records[0]["status"] = "missing"
    records[0]["value"] = ""
    report = assess_records(records, POLICY)
    assert report["data"]["unusable_rows"] == 1
    assert report["data"]["data_quality_gate"] == "BLOCKED"
    assert report["decision"] == "NO_GO_MODEL_TRAINING"


def test_ml_status_endpoint_reports_experimental_state(monkeypatch, tmp_path):
    from app.mlops import api as ml_api

    report = assess_records(rows_fixture(), POLICY)
    report_path = tmp_path / "assessment.json"
    report_path.write_text(json.dumps(report), encoding="utf-8")
    monkeypatch.setattr(ml_api, "REPORT", report_path)
    with TestClient(create_app()) as client:
        response = client.get("/api/ml/status")
    assert response.status_code == 200
    assert response.json()["model_available"] is False
    assert response.json()["state"] == "experimental_no_model"
    assert response.json()["rows"] == 22
    assert response.json()["max_periods_per_series"] == 1

