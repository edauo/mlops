import copy

import pytest

from scripts.ml_campaign.validate_automl_pilots_flow import compare_pilots


def pilot_reports():
    common = {
        "source_provider": "data.gov.ma",
        "gold_sha256": "gold",
        "dataset_sha256": "dataset",
        "train_periods": {"start": "2019-01", "end": "2023-08", "rows": 56},
        "validation_periods": {"start": "2023-09", "end": "2025-02", "rows": 18},
        "test_periods": {"start": "2025-03", "end": "2026-08", "rows": 18},
        "metrics": {"naive_lag_1": {"mae": 0.5, "rmse": 0.64}},
        "promotion_decision": "not_evaluated",
    }
    flaml = {
        **common,
        "metrics": {**common["metrics"], "flaml_automl": {"mae": 0.55, "rmse": 0.67}},
        "mlflow_run_id": "flaml-run",
    }
    h2o = {
        **common,
        "metrics": {**common["metrics"], "h2o_automl": {"mae": 0.82, "rmse": 0.90}},
        "mlflow_run_id": "h2o-run",
    }
    return flaml, h2o


def test_quality_gate_keeps_naive_baseline_when_candidates_are_worse():
    report = compare_pilots(*pilot_reports())

    assert report["reference_champion"] == "naive_lag_1"
    assert report["production_promotion"] is False
    assert set(report["candidate_decisions"].values()) == {"baseline_retained"}


def test_quality_gate_rejects_different_dataset_versions():
    flaml, h2o = pilot_reports()
    h2o = copy.deepcopy(h2o)
    h2o["dataset_sha256"] = "different"

    with pytest.raises(ValueError, match="dataset_sha256"):
        compare_pilots(flaml, h2o)
