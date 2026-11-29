import io
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from streamlit.testing.v1 import AppTest

from app.analytics import sensitivity
from app.observatory import ComparisonRequest


def test_synthetic_comparator_direction_and_weight(monkeypatch):
    metadata = {"dimension": "region", "grain": "year", "periods": ["2022-01-01"],
                "producer": "Fixture synthétique", "license": "test", "quality_status": "PASS",
                "catalog_url": "https://data.gov.ma/", "resource_url": "https://data.gov.ma/",
                "dataset_version_id": 1, "retrieved_at": "2022-01-01", "unit": "unités de test",
                "source_resource_id": "synthetic", "source_locator": "Fixture"}
    synthetic_catalog = [{**metadata, "code": code, "label": label} for code, label in [("a", "Test A"), ("b", "Test B")]]
    synthetic_entities = [{"code": "x", "label": "Test X"}, {"code": "y", "label": "Test Y"}]
    grid = {(code, entity): {**metadata, "entity": entity, "starts_on": "2022-01-01",
                            "status": "observed", "value": value}
            for code, entity, value in [("a", "x", 1), ("a", "y", 2), ("b", "x", 3), ("b", "y", 4)]}

    def fake_urlopen(request, timeout):
        info = urlsplit(request.full_url)
        if info.path == "/api/indicators":
            result = synthetic_catalog
        elif info.path == "/api/regions":
            result = synthetic_entities
        elif info.path == "/api/observations":
            code = parse_qs(info.query)["indicator"][0]
            result = {"items": [row for (indicator, _), row in grid.items() if indicator == code]}
        else:
            query = ComparisonRequest.model_validate_json(request.data)
            result = sensitivity(query.entities, query.criteria, grid)
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py").run()
    ui.sidebar.radio[0].set_value("Comparateur").run()
    ui.selectbox(key="direction-b").set_value("min").run()
    assert not ui.exception
    assert list(ui.dataframe[1].value["Rang"]) == [1, 1]
    ui.number_input(key="weight-a").set_value(100).run()
    assert not ui.exception
    assert list(ui.dataframe[1].value["Catégorie"]) == ["Test Y", "Test X"]
    assert list(ui.dataframe[1].value["Score /100"]) == [66.66666667, 33.33333333]
