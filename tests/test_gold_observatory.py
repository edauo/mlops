"""Observatoire page reads the Gold API (/api/gold/...) for every published domain."""

import io
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from streamlit.testing.v1 import AppTest

from frontend import gold_observatory as gold

DOMAINS = [{"domain": name, "observations": n, "indicators": 1, "first_period": "2005-01-01",
            "last_period": "2022-12-31"} for name, n in [
    ("Agriculture", 323), ("Assurances", 3116), ("CNSS", 152), ("CNSS_AMO", 27), ("CNSS_Prestations", 44),
    ("Commerce_Exterieur", 1954), ("Consommation", 1542), ("Construction", 457605), ("Demographie", 13),
    ("Energie", 714), ("Entrepreneuriat", 6), ("Financement", 12846), ("Finances_Publiques", 44),
    ("HCP_Chomage", 6746), ("HCP_Inflation", 343844), ("HCP_PIB", 1951), ("Industrie", 392),
    ("Numerique", 1449), ("Tourisme", 639), ("Transport_Logistique", 169)]]
INDICATOR = {"indicator_key": "CNSS:entreprises_declarantes", "indicator": "Entreprises déclarantes",
             "domain": "CNSS", "measure_type": "count", "aggregation": "non_additive", "unit": "entreprises",
             "frequency": "annual", "observations": 4, "first_period": "2021-01-01", "last_period": "2022-12-31"}


def _row(region, year, value, **extra):
    return {"domain": "CNSS", "indicator_key": INDICATOR["indicator_key"], "frequency": "annual",
            "starts_on": f"{year}-01-01", "ends_on": f"{year}-12-31", "value": value, "unit": "entreprises",
            "geography": region, "sector": None, "category": None, "source_locator": f"Feuil1!B{year - 2000}",
            "source_url": "https://data.gov.ma/data/fr/dataset/d/resource/r/download/x.xlsx",
            "dataset_id": "d", "sha256": "a" * 64, "review_status": "CANDIDATE", **extra}


ROWS = [_row("Casablanca-Settat", 2021, 97500), _row("Casablanca-Settat", 2022, 102595),
        _row("Rabat-Salé-Kénitra", 2021, 30000), _row("Rabat-Salé-Kénitra", 2022, 31000)]


def fake_gold(path, params):
    params = params or {}
    if path == "gold/domains":
        return {"items": DOMAINS}
    if path == "gold/indicators":
        return {"items": [INDICATOR] if params["domain"] == "CNSS" else []}
    if path == "gold/observations":
        items = [r for r in ROWS if params["start"] <= r["starts_on"] and r["ends_on"] <= params["end"]]
        return {"items": items[params["offset"]:params["offset"] + params["limit"]], "has_more": False}
    if path == "gold/timeseries":
        return {"items": [r for r in ROWS if r["geography"] == params.get("geography")]}
    raise AssertionError(path)


def test_periods_cover_indicator_range_most_recent_first():
    assert gold.candidate_periods(INDICATOR) == ("year", ["2022-01-01", "2021-01-01"])
    quarterly = {**INDICATOR, "frequency": "quarterly", "first_period": "2023-04-01", "last_period": "2023-12-31"}
    assert gold.candidate_periods(quarterly) == ("quarter", ["2023-10-01", "2023-07-01", "2023-04-01"])
    monthly = {**INDICATOR, "frequency": "monthly", "first_period": "2024-11-01", "last_period": "2025-01-31"}
    assert gold.candidate_periods(monthly)[1] == ["2025-01-01", "2024-12-01", "2024-11-01"]
    assert gold.period_end("2023-10-01", "quarter") == "2023-12-31"
    assert gold.period_end("2024-02-01", "month") == "2024-02-29"
    assert gold.period_end("2022-01-01", "year") == "2022-12-31"


def test_period_load_filters_server_side_and_shapes_rows():
    calls = []

    def fetch(path, params):
        calls.append((path, params))
        return fake_gold(path, params)

    rows, capped = gold.load_period(fetch, "CNSS", INDICATOR["indicator_key"], "2022-01-01", "year")
    assert not capped and len(rows) == 2
    assert calls[0][1] == {"domain": "CNSS", "indicator": INDICATOR["indicator_key"], "start": "2022-01-01",
                           "end": "2022-12-31", "limit": 500, "offset": 0}
    assert gold.available_dimensions(rows) == ["geography"]
    shaped = gold.to_observation(rows[0], "geography")
    assert shaped["entity_label"] == "Casablanca-Settat" and shaped["grain"] == "year"
    assert shaped["resource_url"].startswith("https://data.gov.ma/")


def test_category_labels_and_national_rows():
    label = gold.entity_label('{"geography_level": "region", "product": "Bois", "trade": "Menuiserie"}')
    assert label == "Bois · Menuiserie"
    national = {**ROWS[0], "geography": None}
    assert gold.available_dimensions([national, ROWS[1]]) == ["geography", "national"]
    assert gold.rows_for_dimension([national, ROWS[1]], "national") == [national]


def test_series_metrics_and_incompatible_series():
    series = gold.load_series(fake_gold, "CNSS", INDICATOR["indicator_key"], "geography", "Casablanca-Settat")
    assert series["compatible"] and series["metrics"]["absolute"] == 5095
    duplicated = gold.series_metrics([gold.to_observation(r, "geography") for r in (ROWS[0], ROWS[0])])
    assert not duplicated["compatible"] and duplicated["reason"]


def test_observatory_page_lists_all_gold_domains_and_renders(monkeypatch):
    def fake_urlopen(request, timeout):
        info = urlsplit(request.full_url)
        params = {key: values[0] for key, values in parse_qs(info.query).items()}
        for key in ("limit", "offset"):
            if key in params:
                params[key] = int(params[key])
        path = info.path.removeprefix("/api/")
        result = fake_gold(path, params) if path.startswith("gold/") else {}
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py", default_timeout=20).run()
    ui.sidebar.radio[0].set_value("Observatoire").run()
    assert not ui.exception
    domain_box = ui.selectbox(key="observatory-domain")
    assert len(domain_box.options) == 20
    domain_box.set_value("CNSS").run()
    assert not ui.exception
    assert ui.selectbox(key="observatory-indicator").value == INDICATOR["indicator_key"]
    table = next(frame.value for frame in ui.dataframe if "Catégorie" in frame.value.columns)
    assert set(table["Catégorie"]) == {"Casablanca-Settat", "Rabat-Salé-Kénitra"}
    assert 102595 in set(table["Valeur"])
