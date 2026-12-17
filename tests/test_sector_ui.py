import io
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app import sectors
from app.semantic import catalogue
from tests.test_sectors import emploi_data

HOME = Path(__file__).resolve().parents[1] / "frontend/home.py"


def fake_backend(monkeypatch, calls, tweak=None):
    cat = catalogue()
    available = {"HCP_Chomage", "CNSS"}
    listing = {"items": [sectors.sector_summary(sector, available) for sector in cat.sectors], "gold_checked": True}
    series, cuts = emploi_data()
    overview = sectors.build_overview(cat.sector("emploi"), cat, series, cuts)
    overview["sector"] = sectors.sector_summary(cat.sector("emploi"), available)
    overview = json.loads(json.dumps(overview, default=str))
    if tweak:
        tweak(overview)
    profiles = {"items": [{"id": "porteur", "label": "Porteur de projet", "pitch": "", "fields": []},
                          {"id": "diplome", "label": "Jeune diplômé", "pitch": "", "fields": []}]}

    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1].split("?")[0]
        calls.append(path)
        payloads = {"sectors": listing, "sectors/emploi/overview": overview, "journey/profiles": profiles,
                    "ml/chomage/benchmark": {"test": "2023Q1–2025Q4",
                                             "results": [{"model": "naive", "test": {"mae": 0.45}}]},
                    "ml/chomage/predict": {"forecast_quarter": "2026-01-01", "forecast_rate_pct": 12.5}}
        if path not in payloads:
            raise OSError(path)
        return io.BytesIO(json.dumps(payloads[path]).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)


def page_text(ui):
    markdown = [item.value for item in ui.markdown if not item.value.lstrip().startswith("<style>")]
    return " ".join(markdown + [item.value for item in ui.caption]
                    + [item.value for item in ui.header])


def test_home_lists_sector_tiles_and_profiles(monkeypatch):
    calls = []
    fake_backend(monkeypatch, calls)
    ui = AppTest.from_file(HOME, default_timeout=20).run()
    assert not ui.exception
    text = page_text(ui)
    assert "Emploi &amp; chômage" in text or "Emploi & chômage" in text
    assert "En préparation" in text and "Données certifiées" in text
    assert any(button.label == "Porteur de projet" for button in ui.button)
    assert "MLOps" not in text and "MAE" not in text


def test_home_tile_opens_the_sector_page(monkeypatch):
    calls = []
    fake_backend(monkeypatch, calls)
    ui = AppTest.from_file(HOME, default_timeout=20).run()
    ui.button(key="home-sector-emploi").click().run()
    assert not ui.exception
    assert any("Le chômage recule-t-il, et pour qui ?" in item.value for item in ui.header)
    assert "sectors/emploi/overview" in calls


def test_sector_page_shows_kpis_insights_projection_and_sources(monkeypatch):
    calls = []
    fake_backend(monkeypatch, calls)
    ui = AppTest.from_file(HOME, default_timeout=20).run()
    ui.switch_page("views/secteur.py").run()
    assert not ui.exception
    text = page_text(ui)
    assert "12,5%" in text and "▼" in text and "is-good" in text  # baisse du chômage = favorable
    assert "Ce qu'il faut retenir" in " ".join(item.value for item in ui.subheader)
    assert text.count("bn-insight__figure") == 3
    assert "erreur habituelle" in text and "± 0,45 pt" in text
    assert "Source · " in text and "MAE" not in text


def test_planned_sector_shows_no_numbers(monkeypatch):
    calls = []
    fake_backend(monkeypatch, calls)
    ui = AppTest.from_file(HOME, default_timeout=20).run()
    ui.session_state["sector_id"] = "education"
    ui.switch_page("views/secteur.py").run()
    assert not ui.exception
    text = page_text(ui)
    assert "en préparation" in text and 'class="bn-kpi"' not in text
    assert "sectors/education/overview" not in calls


def test_profile_button_opens_the_journey(monkeypatch):
    calls = []
    fake_backend(monkeypatch, calls)
    ui = AppTest.from_file(HOME, default_timeout=20).run()
    ui.button(key="home-profile-diplome").click().run()
    assert ui.session_state["journey-profile"] == "diplome"
    assert "journey/profiles" in calls


def test_sector_chart_shows_underlying_trend_and_atypical_points(monkeypatch):
    def add_anomaly(overview):
        headline = overview["kpis"][0]
        point = headline["series"][5]
        headline["underlying"] = {"method": "stl", "from_label": "T4 2024", "label": "T4 2025", "display": "-0,27 pt",
                                  "from_period": "2024-10-01", "period": "2025-10-01"}
        headline["anomalies"] = [{"period": point["period"], "value": point["value"], "label": "T2 2023",
                                  "display": "13,1%", "expected_display": "12,2%", "side": "au-dessus"}]
        overview["headline"] = headline

    calls = []
    fake_backend(monkeypatch, calls, add_anomaly)
    ui = AppTest.from_file(HOME, default_timeout=20).run()
    ui.switch_page("views/secteur.py").run()
    assert not ui.exception
    text = page_text(ui)
    assert "Tendance de fond, hors effets saisonniers (T4 2024 → T4 2025) : -0,27 pt." in text
    assert "point atypique" in text and "T2 2023" in text
