import io
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

SERIES = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le milieu (Trimestriel)"
BENCHMARK = json.loads((Path(__file__).resolve().parents[1] / "app/mlops/unemployment_benchmark.json").read_text())


def test_unemployment_page_shows_forecast_and_leaderboard(monkeypatch):
    rows = [{"starts_on": f"{2006 + i // 4}-{3 * (i % 4) + 1:02d}-01", "value": 9.0 + (i % 5) / 10,
             "category": "Ensemble | National", "frequency": "quarterly", "unit": "%"} for i in range(80)]
    calls = []

    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1].split("?")[0]
        calls.append(path)
        if path == "gold/indicators":
            result = {"items": [{"indicator_key": SERIES, "indicator": "Taux de chômage (Trimestriel)"}]}
        elif path == "gold/observations":
            result = {"items": rows, "has_more": False}
        elif path == "ml/chomage/benchmark":
            result = BENCHMARK
        elif path == "ml/chomage/predict":
            result = {"forecast_quarter": "2026-01-01", "forecast_rate_pct": 9.4,
                      "benchmark_mlflow_run_id": "run", "benchmark_dataset_sha256": "sha"}
        else:
            raise AssertionError(path)
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py", default_timeout=20).run()
    ui.sidebar.radio[0].set_value("Chômage & prévision").run()
    assert not ui.exception
    assert any("Chômage & prévision" in item.value for item in ui.header)
    assert "ml/chomage/predict" in calls
    page_html = " ".join(item.value for item in ui.markdown)
    assert "Prévision T+1" in page_html and "9,4 %" in page_html
    assert "Marge d’erreur habituelle" in page_html and "± 0,45 pt" in page_html
    # Le vocabulaire technique des modèles ne s'affiche plus côté utilisateur.
    assert "MAE" not in page_html and "Ridge" not in page_html
