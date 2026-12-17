import asyncio
from decimal import Decimal

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import sectors
from app.main import create_app
from app.semantic import catalogue

URL = "https://www.data.gov.ma/data/fr/dataset/x/resource/y"
NATIONAL = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le milieu (Trimestriel)"


def quarterly(values, start_year=2022, unit="%", sha="a" * 64):
    rows = []
    for index, value in enumerate(values):
        year, quarter = start_year + index // 4, index % 4
        rows.append({"starts_on": f"{year}-{3 * quarter + 1:02d}-01", "ends_on": None, "value": Decimal(str(value)),
                     "unit": unit, "frequency": "quarterly", "indicator": "Taux de chômage", "source_url": URL,
                     "sha256": sha, "source_locator": "A1"})
    return rows


def cut_rows(pairs, period="2025-10-01", unit="%", frequency="quarterly"):
    return [{"starts_on": period, "value": Decimal(str(value)), "unit": unit, "frequency": frequency,
             "indicator": "x", "source_url": URL, "sha256": "b" * 64, "label": label} for label, value in pairs]


@pytest.fixture(autouse=True)
def clear_caches():
    sectors._domain_cache.clear()
    sectors._overview_cache.clear()
    yield
    sectors._domain_cache.clear()
    sectors._overview_cache.clear()


def emploi_data():
    national = quarterly([13.0, 12.8, 12.6, 13.1, 13.3, 13.1, 12.9, 13.2, 13.4, 13.0, 12.8, 12.6, 13.0, 12.9, 12.7, 12.5])
    series = {"chomage_national": national,
              "chomage_jeunes": quarterly([36 + i / 10 for i in range(16)]),
              "chomage_urbain": quarterly([16.5] * 16),
              "chomage_rural": quarterly([6.0 + (i % 2) / 10 for i in range(16)])}
    cuts = {"chomage_par_age": cut_rows([("15 - 24 | National", 37.2), ("25 - 34 | National", 20.0),
                                         ("45 et plus | National", 3.7)]),
            "salaries_par_region": cut_rows([("Casablanca-Settat", 1550018), ("Oriental", 120000)],
                                            period="2022-01-01", unit="entreprises", frequency="annual")}
    return series, cuts


def test_catalogue_references_are_consistent():
    cat = catalogue()
    ids = [sector.id for sector in cat.sectors]
    assert {"emploi", "prix", "croissance", "btp", "finances_publiques", "banque", "education",
            "territoires"} <= set(ids)
    assert cat.sector("education").planned
    assert cat.series["chomage_national"].indicator == NATIONAL
    assert cat.series["chomage_national"].direction == "higher_is_worse"
    # Clé Gold avec espace insécable : la configuration doit la reproduire à l'identique.
    assert " " in cat.series["va_construction"].indicator


def test_build_overview_is_deterministic_and_sourced():
    cat = catalogue()
    series, cuts = emploi_data()
    overview = sectors.build_overview(cat.sector("emploi"), cat, series, cuts)
    headline = overview["headline"]
    assert headline["latest"] == {"period": "2025-10-01", "label": "T4 2025", "value": 12.5, "display": "12,5%"}
    assert headline["change"]["value"] == -0.2 and headline["change"]["unit"] == "pt"
    assert headline["yoy"]["value"] == -0.1 and headline["yoy"]["from_label"] == "T4 2024"
    assert headline["trend"]["direction"] in {"baisse", "stable", "hausse"}
    assert overview["breakdown"]["items"][0] == {"label": "15 - 24", "value": 37.2, "display": "37,2%",
                                                 "share_pct": None, "rank": 1}
    # Unité corrigée par la couche sémantique : les salariés ne sont pas des « entreprises ».
    assert overview["ranking"]["items"][0]["display"] == "1 550 018 personnes"
    assert len(overview["insights"]) == 3
    assert all(item["figure"] and item["source"]["url"] == URL for item in overview["insights"])
    assert "Baisse de 0,2 pt par rapport à T3 2025" in overview["insights"][0]["text"]
    assert overview["sources"] == [{"label": "HCP — Enquête nationale sur l'emploi", "url": URL},
                                   {"label": "CNSS — Salariés déclarés", "url": URL}][: len(overview["sources"])]
    assert overview == sectors.build_overview(cat.sector("emploi"), cat, series, cuts)


def test_conflicting_duplicates_are_never_shown():
    cat = catalogue()
    series, cuts = emploi_data()
    series["chomage_rural"] = series["chomage_rural"] + [dict(series["chomage_rural"][-1], value=Decimal("9.9"))]
    cuts["chomage_par_age"] += cut_rows([("15 - 24 | National", 40.0)])
    overview = sectors.build_overview(cat.sector("emploi"), cat, series, cuts)
    rural = next(kpi for kpi in overview["kpis"] if kpi["id"] == "chomage_rural")
    assert rural["latest"] is None and rural["warnings"]
    assert "15 - 24" not in [item["label"] for item in overview["breakdown"]["items"]]
    assert overview["breakdown"]["excluded_ambiguous"] == ["15 - 24"]


def test_share_of_national_uses_a_published_total_at_the_same_period():
    cat = catalogue()
    cut = cat.cuts["salaries_par_region"]
    national = {"latest": {"period": "2022-01-01", "value": 4000000.0}}
    result = sectors.build_cut(cut, cut_rows([("Casablanca-Settat", 1000000), ("Oriental", 200000)],
                                             period="2022-01-01", frequency="annual"), national)
    assert [item["share_pct"] for item in result["items"]] == [25.0, 5.0]
    assert result["share_basis"] == "total national publié"
    other_year = sectors.build_cut(cut, cut_rows([("Casablanca-Settat", 1000000)], period="2022-01-01",
                                                 frequency="annual"), {"latest": {"period": "2021-01-01", "value": 1.0}})
    assert other_year["items"][0]["share_pct"] is None


def client(monkeypatch, domains, data=None):
    async def fake_domains(settings):
        if domains is None:
            raise HTTPException(503, "down")
        return set(domains)

    async def fake_data(settings, sector, cat):
        return data or emploi_data()

    monkeypatch.setattr(sectors, "fetch_domains", fake_domains)
    monkeypatch.setattr(sectors, "fetch_sector_data", fake_data)
    return TestClient(create_app(probe=lambda _: asyncio.sleep(0)))


def test_sectors_route_marks_missing_gold_domains_as_planned(monkeypatch):
    response = client(monkeypatch, {"HCP_Chomage", "CNSS", "HCP_Inflation"}).get("/api/sectors")
    assert response.status_code == 200
    body = response.json()
    status = {item["id"]: item["status"] for item in body["items"]}
    assert body["gold_checked"] is True
    assert status["emploi"] == "disponible" and status["prix"] == "disponible"
    assert status["education"] == "en_preparation"
    assert status["croissance"] == "en_preparation"  # HCP_PIB absent de cette base
    croissance = next(item for item in body["items"] if item["id"] == "croissance")
    assert croissance["missing_domains"] == ["HCP_PIB"]


def test_sectors_route_survives_database_outage(monkeypatch):
    body = client(monkeypatch, None).get("/api/sectors").json()
    assert body["gold_checked"] is False
    assert {item["id"]: item["status"] for item in body["items"]}["education"] == "en_preparation"


def test_overview_route_returns_numbers_only_for_certified_sectors(monkeypatch):
    api = client(monkeypatch, {"HCP_Chomage", "CNSS"})
    body = api.get("/api/sectors/emploi/overview").json()
    assert body["sector"]["status"] == "disponible"
    assert body["headline"]["latest"]["display"] == "12,5%"
    planned = api.get("/api/sectors/education/overview").json()
    assert planned["sector"]["status"] == "en_preparation"
    assert planned["kpis"] == [] and planned["insights"] == [] and planned["headline"] is None
    missing = api.get("/api/sectors/prix/overview").json()  # HCP_Inflation absent
    assert missing["sector"]["status"] == "en_preparation" and missing["kpis"] == []
    assert api.get("/api/sectors/inconnu/overview").status_code == 404
    assert api.get("/api/sectors/DROP%20TABLE/overview").status_code == 422


def test_overview_route_is_cached(monkeypatch):
    calls = []
    api = client(monkeypatch, {"HCP_Chomage", "CNSS"})
    original = sectors.fetch_sector_data

    async def counting(settings, sector, cat):
        calls.append(sector.id)
        return await original(settings, sector, cat)

    monkeypatch.setattr(sectors, "fetch_sector_data", counting)
    api.get("/api/sectors/emploi/overview")
    api.get("/api/sectors/emploi/overview")
    assert calls == ["emploi"]


def test_legacy_activity_sector_list_moved():
    paths = create_app(probe=lambda _: asyncio.sleep(0)).openapi()["paths"]
    assert "/api/activity-sectors" in paths and "/api/sectors" in paths


def test_kpis_carry_underlying_trend_and_anomalies():
    pytest.importorskip("statsmodels")
    series, cuts = emploi_data()
    values = [12.0 + 0.02 * i + (0.4, -0.1, -0.3, 0.0)[i % 4] for i in range(32)]
    values[-2] += 3.0
    series["chomage_national"] = quarterly([round(v, 1) for v in values], start_year=2018)
    overview = sectors.build_overview(catalogue().sector("emploi"), catalogue(), series, cuts)
    kpi = overview["kpis"][0]
    assert kpi["underlying"]["method"] == "stl" and kpi["underlying"]["display"].endswith("pt")
    assert kpi["anomalies"][-1]["label"] == "T3 2025" and kpi["anomalies"][-1]["side"] == "au-dessus"
    assert kpi["anomalies"][-1]["display"] == "15,3%"
    atypical = [i for i in overview["insights"] if i["text"].startswith("Point atypique")]
    assert atypical and "T3 2025" in atypical[0]["text"] and atypical[0]["source"]["url"] == URL
