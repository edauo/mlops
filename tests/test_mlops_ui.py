import io
import json
from pathlib import Path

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
        else:
            raise AssertionError(path)
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py").run()
    ui.switch_page("views/interne_modeles.py").run()
    assert not ui.exception
    assert any("Suivi technique des modèles" in item.value for item in ui.header)
    # La route existe mais reste cachée de la navigation utilisateur.
    home = (Path(__file__).resolve().parents[1] / "frontend/home.py").read_text(encoding="utf-8")
    assert 'st.Page("views/interne_modeles.py", title="Suivi technique des modèles", visibility="hidden")' in home
    assert "MLOps" not in home
    assert any("Aucune prévision n'est publiée" in item.value for item in ui.warning)
    assert any(item.label == "Observations auditées" and item.value == "22" for item in ui.metric)
