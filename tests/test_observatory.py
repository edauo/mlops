import os
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.analytics import comparison, missing_periods, sensitivity, temporal_metrics
from app.main import create_app
from app.observatory import Criterion

FIRST, LAST = date(2020, 1, 1), date(2022, 1, 1)


def test_variations_and_cagr():
    result = temporal_metrics(Decimal(100), Decimal(121), FIRST, LAST, "year")
    assert result == {"absolute": 21, "relative_pct": 21, "cagr_pct": 10}


def test_zero_negative_and_gaps():
    assert temporal_metrics(Decimal(0), Decimal(10), FIRST, LAST, "year") == {
        "absolute": 10, "relative_pct": None, "cagr_pct": None,
    }
    assert temporal_metrics(Decimal(10), Decimal(-1), FIRST, LAST, "year")["cagr_pct"] is None
    assert temporal_metrics(Decimal(10), Decimal(11), FIRST, LAST, "month")["cagr_pct"] is None
    assert missing_periods([FIRST, LAST], "year") == [date(2021, 1, 1)]


def synthetic_grid():
    return {(code, entity): {"status": "observed", "value": Decimal(value), "unit": "unité test",
                            "dataset_version_id": 1, "source_resource_id": "synthetic"}
            for code, entity, value in [("a", "x", 10), ("a", "y", 20), ("b", "x", 50), ("b", "y", 90)]}


def test_weighted_minmax_and_ties():
    grid = synthetic_grid()
    criteria = [Criterion(indicator="a", weight=3), Criterion(indicator="b", weight=1, direction="min")]
    result = comparison(["x", "y"], criteria, grid)
    assert result["criteria_used"] == 2
    assert result["ranking"] == [{"entity": "y", "score": 75, "rank": 1}, {"entity": "x", "score": 25, "rank": 2}]
    assert result["details"][0]["normalized"] == 0
    assert result["details"][1]["contribution"] == 75
    criteria[0].weight = 1
    assert [row["rank"] for row in comparison(["x", "y"], criteria, grid)["ranking"]] == [1, 1]


def test_constant_criterion_and_missing():
    grid = synthetic_grid()
    grid["b", "y"]["value"] = grid["b", "x"]["value"]
    criteria = [Criterion(indicator="a"), Criterion(indicator="b")]
    result = comparison(["x", "y"], criteria, grid)
    assert all(row["constant"] and row["normalized"] == 50 for row in result["details"][2:])
    grid["b", "y"].update(value=None, status="missing")
    descriptive = comparison(["x", "y"], criteria, grid)
    assert descriptive["status"] == "descriptive" and descriptive["criteria_used"] == 0
    assert descriptive["details"][-1]["observation"]["value"] is None
    assert descriptive["details"][-1]["contribution"] is None


def test_different_versions_block_score():
    grid = synthetic_grid()
    grid["b", "y"]["dataset_version_id"] = 2
    result = comparison(["x", "y"], [Criterion(indicator="a"), Criterion(indicator="b")], grid)
    assert result["status"] == "descriptive" and not result["ranking"]


def test_sensitivity_is_reproducible_and_reports_rank_change():
    criteria = [Criterion(indicator="a"), Criterion(indicator="b", direction="min")]
    result = sensitivity(["x", "y"], criteria, synthetic_grid())
    assert result == sensitivity(["x", "y"], criteria, synthetic_grid())
    assert result["unstable"] and len(result["scenarios"]) == 4
    assert criteria[0].weight == 1


@pytest.mark.skipif(os.environ.get("MEI_TEST_POSTGRES") != "1", reason="PostgreSQL de recette non activé")
def test_real_data_and_api_contract():
    with TestClient(create_app()) as client:
        metadata = client.get("/api/indicators").json()
        assert {row["code"] for row in metadata} == {"cnss_declarants"}
        assert {row["dimension"] for row in metadata} == {"region", "sector"}
        assert client.get("/api/indicators/cnss_declarants").json() == metadata
        assert client.get("/api/indicators/absent").status_code == 404
        for dimension, endpoint, count in [("region", "regions", 12), ("sector", "activity-sectors", 10)]:
            entities = client.get(f"/api/{endpoint}").json()
            assert len(entities) == count
            codes = [row["code"] for row in entities][:2]
            params = {"indicator": "cnss_declarants", "period": "2022-01-01", "dimension": dimension}
            rows = client.get("/api/observations", params=params).json()["items"]
            assert len(rows) == count and sum(row["value"] for row in rows) == 316038
            assert all(row["dataset_id"] and row["sha256"] and "data.gov.ma" in row["resource_url"] and row["source_locator"] for row in rows)
            filtered = client.get("/api/observations", params={**params, "entity": codes, "limit": 1}).json()
            assert len(filtered["items"]) == 1 and filtered["has_more"]
            series = client.get("/api/timeseries", params={"indicator": "cnss_declarants", "dimension": dimension, "entity": codes[0]}).json()
            assert len(series["items"]) == 1 and series["metrics"] is None
            payload = {"dimension": dimension, "period": "2022-01-01", "entities": codes,
                       "criteria": [{"indicator": "cnss_declarants", "weight": 50}]}
            result = client.post("/api/comparisons", json=payload).json()
            assert result["status"] == "descriptive" and len(result["details"]) == 2
            assert client.post("/api/comparisons/sensitivity", json=payload).json()["scenarios"] == []
            payload["criteria"][0]["weight"] = -1
            assert client.post("/api/comparisons", json=payload).status_code == 422
            assert client.get("/api/observations", params={**params, "period": "1900-01-01"}).json()["items"] == []
