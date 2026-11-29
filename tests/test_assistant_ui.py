import io
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_assistant_page_displays_status_and_sources(monkeypatch):
    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1]
        if path == "indicators":
            result = [{"code": "cnss_declarants", "label": "Entreprises déclarantes CNSS",
                       "dimension": "region", "grain": "year", "periods": ["2022-01-01"],
                       "producer": "CNSS", "license": "ODbL", "quality_status": "PASS",
                       "catalog_url": "https://www.data.gov.ma/", "resource_url": "https://data.gov.ma/",
                       "retrieved_at": "2026-11-23", "dataset_version_id": 1, "source_resource_id": "fixture"}]
        elif path == "assistant/status":
            result = {"llm_provider": "ollama", "llm_model": "qwen2.5:7b", "llm_available": True,
                      "rag_index_available": True}
        else:
            raise AssertionError(path)
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py").run()
    ui.sidebar.radio[0].set_value("Assistant économique").run()
    assert not ui.exception
    assert any("Assistant économique" in item.value for item in ui.header)
    assert any("qwen2.5:7b" in item.value for item in ui.caption)
