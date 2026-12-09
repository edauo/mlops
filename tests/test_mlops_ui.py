import io
import json
from pathlib import Path
from urllib.error import HTTPError

from streamlit.testing.v1 import AppTest


def test_ml_page_shows_no_model_without_prediction(monkeypatch):
    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1]
        if path == "indicators":
            payload = [{"code": "cnss_declarants", "label": "Entreprises déclarantes CNSS", "dimension": "region", "grain": "year", "periods": ["2022-01-01"], "producer": "CNSS", "license": "ODbL", "quality_status": "PASS", "catalog_url": "https://www.data.gov.ma/", "resource_url": "https://www.data.gov.ma/", "retrieved_at": "2026-11-19", "dataset_version_id": 1, "source_resource_id": "test"}]
        elif path == "ml/status":
            payload = {
                "state": "experimental_no_model", "model_available": False,
                "decision": "NO_GO_MODEL_TRAINING",
                "message": "Aucune prévision n'est publiée.", "rows": 22,
                "indicator_count": 1, "max_periods_per_series": 1,
                "recommendation": "Auditer davantage de périodes.",
            }
        elif path == "ml/ready":
            raise HTTPError(
                request.full_url, 503, "No approved model", {},
                io.BytesIO(b'{"detail":"No verified model is loaded"}'),
            )
        else:
            raise AssertionError(path)
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py").run(timeout=10)
    ui.sidebar.radio[0].set_value("Machine Learning").run(timeout=10)
    assert not ui.exception
    assert any("Machine Learning" in item.value for item in ui.header)
    assert any("Aucune prévision n'est publiée" in item.value for item in ui.warning)
    assert any(item.label == "Observations auditées" and item.value == "22" for item in ui.metric)
