import asyncio
import io
import json
import random
from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.assistant import chart_explainer
from app.assistant.chart_explainer import (
    ExplainChartRequest,
    build_evidence,
    chart_claims_supported,
    deterministic_explanation,
    explain,
)
from app.assistant.evidence_validator import numeric_claims_supported
from app.config import Settings
from app.main import create_app

URL = "https://data.gov.ma/data/fr/dataset/chomage"


def rows(values, start_year=2015, unit="%", frequency="annual"):
    return [{"starts_on": date(start_year + i, 1, 1), "ends_on": date(start_year + i, 12, 31),
             "value": Decimal(str(v)), "unit": unit, "frequency": frequency, "indicator": "Taux",
             "source_url": URL, "sha256": "a" * 64} for i, v in enumerate(values)]


def body(n=2):
    return ExplainChartRequest(title="Taux", series=[
        {"domain": "HCP_Chomage", "indicator": "k", "label": label, "category": label}
        for label in ["Urbain", "Rural"][:n]])


def test_stats_are_deterministic_and_in_points_for_rates():
    evidence, warnings = build_evidence(body(), [rows([10, 11, 12.5, 12, 13]), rows([4, 4.5, 5, 5.2, 5.9])])
    urban = evidence["series_stats"][0]
    assert urban["change_over_window"]["absolute_change"] == Decimal("3.00")
    assert urban["change_over_window"]["absolute_change_unit"] == "points de pourcentage"
    assert urban["change_over_window"]["relative_change_pct"] == Decimal("30.00")
    assert urban["maximum"]["value"] == Decimal("13")
    pair = evidence["pairs"][0]
    assert pair["common_points"]["value"] == 5
    assert pair["gap_last_common"]["absolute_change"] == Decimal("7.10")
    assert pair["correlation_levels"]["value"] > Decimal("0.9")
    assert any("peu de points" in w for w in warnings)


def test_conflicting_duplicates_are_not_summarised():
    duplicated = rows([10, 11]) + [{**rows([12])[0], "starts_on": date(2015, 1, 1)}]
    evidence, warnings = build_evidence(body(1), [duplicated])
    assert "points" in evidence["series_stats"][0] and not evidence["series_stats"][0].get("first")
    assert warnings


def test_mixed_frequencies_are_aligned_on_years():
    quarterly = [{**r, "starts_on": date(2015 + i // 4, 3 * (i % 4) + 1, 1), "frequency": "quarterly"}
                 for i, r in enumerate(rows([1, 2, 3, 4, 5, 6, 7, 8]))]
    evidence, warnings = build_evidence(body(), [quarterly, rows([10, 20])])
    assert evidence["pairs"][0]["alignment"].startswith("moyennes annuelles")
    assert any("Fréquences différentes" in w for w in warnings)


def test_validator_accepts_evidence_numbers_and_rejects_invented_ones():
    evidence, _ = build_evidence(body(), [rows([10, 11, 12.5, 12, 13]), rows([4, 4.5, 5, 5.2, 5.9])])
    assert numeric_claims_supported("Urbain passe de 10 à 13 entre 2015 et 2019, soit 3 points (30 %).", evidence)
    assert not numeric_claims_supported("Urbain atteint 14,2 % en 2019.", evidence)


def run_explain(generated):
    settings = Settings(_env_file=None, llm_provider="openai_compatible", llm_model="test-model")
    chart_explainer.generate = lambda *args, **kwargs: generated
    chart_explainer._cache.clear()
    return asyncio.run(explain(body(), settings, [rows([10, 11, 12.5, 12, 13]), rows([4, 4.5, 5, 5.2, 5.9])]))


def test_llm_text_kept_when_grounded_and_replaced_when_invented(monkeypatch):
    original = chart_explainer.generate
    try:
        good = run_explain("**En bref** Urbain passe de 10 à 13 entre 2015 et 2019.")
        assert good["provider"] == "openai_compatible" and "En bref" in good["answer"]
        assert good["sources"][0]["url"] == URL
        bad = run_explain("**En bref** Urbain atteint 42 % à cause de la crise.")
        assert bad["provider"] == "deterministic_fallback"
        assert "Résumé chiffré" in bad["answer"] and any("chiffre" in w for w in bad["warnings"])
    finally:
        chart_explainer.generate = original


def test_route_rejects_more_than_four_series():
    client = TestClient(create_app(probe=lambda _: asyncio.sleep(0)))
    series = [{"domain": "d", "indicator": "i", "label": str(i)} for i in range(5)]
    response = client.post("/api/assistant/explain-chart", json={"title": "t", "series": series})
    assert response.status_code == 422


def test_route_uses_backend_values(monkeypatch):
    async def fake_fetch(_settings, request):
        return [rows([10, 11, 12.5, 12, 13]) for _ in request.series]
    monkeypatch.setattr(chart_explainer, "fetch_series", fake_fetch)
    monkeypatch.setattr(chart_explainer, "generate", lambda *a, **k: "**En bref** de 10 à 13.")
    client = TestClient(create_app(probe=lambda _: asyncio.sleep(0)))
    response = client.post("/api/assistant/explain-chart", json={"title": "t", "series": [
        {"domain": "HCP_Chomage", "indicator": "k", "label": "Ensemble", "category": "Ensemble | National"}]})
    assert response.status_code == 200
    assert response.json()["stats"][0]["last"]["value"] == "13"


def test_unemployment_page_sends_series_identity_to_explainer(monkeypatch):
    series_key = "HCP_Chomage:Taux"
    data = [{"starts_on": f"{2015 + i}-01-01", "value": 9.0 + i / 10, "category": c, "frequency": "annual",
             "unit": "%"} for i in range(6) for c in ("Urbain", "Rural")]
    sent = []

    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1].split("?")[0]
        if path == "gold/indicators":
            result = {"items": [{"indicator_key": series_key, "indicator": "Taux de chômage"}]}
        elif path == "gold/observations":
            result = {"items": data, "has_more": False}
        elif path == "assistant/explain-chart":
            sent.append(json.loads(request.data))
            result = {"answer": "**En bref** texte vérifié.", "provider": "openai_compatible", "model": "m",
                      "stats": [], "pairs": [], "sources": [], "warnings": []}
        elif path == "assistant/status":
            result = {"llm_available": True, "rag_index_available": True}
        else:
            result = None
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py", default_timeout=20).run()
    ui.switch_page("views/chomage_detail.py").run()
    ui.multiselect(key="unemployment-filter-category").set_value(["Urbain", "Rural"]).run()
    ui.button(key="explain-chart-unemployment-button").click().run()
    assert not ui.exception
    assert sent and [s["category"] for s in sent[0]["series"]] == ["Urbain", "Rural"]
    assert all("value" not in s for s in sent[0]["series"])
    assert any("texte vérifié" in item.value for item in ui.markdown)


def test_unemployment_page_hides_empty_sections(monkeypatch):
    data = [{"starts_on": f"{2015 + i}-01-01", "value": 9.0 + i / 10, "category": "Urbain",
             "frequency": "annual", "unit": "%"} for i in range(6)]

    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1].split("?")[0]
        result = {"gold/indicators": {"items": [{"indicator_key": "HCP_Chomage:Autre", "indicator": "Autre taux"}]},
                  "gold/observations": {"items": data, "has_more": False}}.get(path)
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py", default_timeout=20).run()
    ui.switch_page("views/chomage_detail.py").run()
    assert not ui.exception
    page_html = " ".join(item.value for item in ui.markdown)
    assert "Classement des modèles" not in page_html
    assert "Prévision T+1" not in page_html
    assert "Expliquer ce graphe" in page_html


def monthly(values, unit="%"):
    return [{"starts_on": date(2023 + i // 12, i % 12 + 1, 1), "value": Decimal(str(v)), "unit": unit,
             "frequency": "monthly"} for i, v in enumerate(values)]


def request(labels):
    return ExplainChartRequest(title="t", series=[{"domain": "d", "indicator": "i", "label": label}
                                                  for label in labels])


def test_fallback_validates_with_digit_labels_months_and_falls():
    cases = [
        (["15 - 24 ans", "25 - 34 ans"], [rows([20, 22, 25, 24]), rows([10, 11, 9, 8])]),
        (["12 mois", "Rural"], [monthly([5, 6, 7, 6, 5, 4]), monthly([3, 3.5, 4, 4.1, 3.9, 3])]),
        (["Urbain"], [rows([13, 12, 11])]),
        (["A1", "B2", "C3", "D4"], [rows([1, 2, 3, 4, 5]), rows([5, 4, 3, 2, 1]),
                                    rows([2, 2, 3, 3, 4]), rows([4, 5, 6, 7, 8])]),
        (["Ensemble", "45 ans et plus"], [rows([9.1, 9.4, 9.9]), monthly([2, 2.5, 3, 3.2])]),
    ]
    for labels, data in cases:
        evidence, _ = build_evidence(request(labels), data)
        text = deterministic_explanation(evidence)
        assert chart_claims_supported(text, evidence), (labels, text)


def test_fallback_validates_on_random_charts():
    generator = random.Random(7)
    label_pool = ["15 - 24 ans", "25 - 34 ans", "35 - 44 ans", "12 mois et plus", "Urbain", "Rural",
                  "Femmes", "Diplômés niveau 2"]
    for _ in range(200):
        count = generator.randint(1, 4)
        labels = generator.sample(label_pool, count)
        data = []
        for _ in labels:
            values = [round(generator.uniform(0, 40), generator.choice([0, 1, 2])) for _ in range(generator.randint(2, 14))]
            data.append(monthly(values) if generator.random() < 0.4 else rows(values))
        evidence, _ = build_evidence(request(labels), data)
        text = deterministic_explanation(evidence)
        assert chart_claims_supported(text, evidence), (labels, text)


def test_chart_check_still_rejects_invented_or_misattributed_figures():
    evidence, _ = build_evidence(request(["15 - 24 ans", "25 - 34 ans"]),
                                 [rows([20, 22, 25, 24]), rows([10, 11, 9, 8])])
    assert chart_claims_supported("Le taux des 15 - 24 ans atteint 25 % en 2017.", evidence)
    assert chart_claims_supported("Les 25 - 34 ans reculent de -2 points entre 2015 et 2018.", evidence)
    assert not chart_claims_supported("Les 15 - 24 ans atteignent 31 % en 2017.", evidence)
    assert not chart_claims_supported("Les 25 - 34 ans atteignent 25 % en 2017.", evidence)
    assert not chart_claims_supported("Les 15 - 24 ans atteignent 25 % en 2015.", evidence)


def test_observatory_history_sends_series_identity_to_explainer(monkeypatch):
    import importlib.util
    from urllib.parse import parse_qs, urlsplit

    spec = importlib.util.spec_from_file_location("gold_obs_fixtures",
                                                  Path(__file__).with_name("test_gold_observatory.py"))
    fixtures = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixtures)
    sent = []

    def fake_urlopen(request, timeout):
        info = urlsplit(request.full_url)
        params = {key: values[0] for key, values in parse_qs(info.query).items()}
        for key in ("limit", "offset"):
            if key in params:
                params[key] = int(params[key])
        path = info.path.removeprefix("/api/")
        if path == "assistant/explain-chart":
            sent.append(json.loads(request.data))
            result = {"answer": "**En bref** texte vérifié.", "provider": "p", "model": "m", "stats": [],
                      "pairs": [], "sources": [], "warnings": []}
        else:
            result = fixtures.fake_gold(path, params) if path.startswith("gold/") else {}
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py", default_timeout=20).run()
    ui.switch_page("views/observatoire.py").run()
    ui.selectbox(key="observatory-domain").set_value("CNSS").run()
    ui.button(key="explain-chart-observatory-history-button").click().run()
    assert not ui.exception
    series = sent[0]["series"]
    assert len(series) == 1 and series[0]["domain"] == "CNSS"
    assert series[0]["geography"] in {"Casablanca-Settat", "Rabat-Salé-Kénitra"}
    assert any("texte vérifié" in item.value for item in ui.markdown)
    assert not any(button.key == "observatory-ai-explain" for button in ui.button)
    ui.button(key="explain-chart-observatory-ranking-button").click().run()
    assert not ui.exception
    ranking = sent[-1]
    assert ranking["mode"] == "snapshot" and ranking["start"] and ranking["end"]
    assert {item["geography"] for item in ranking["series"]} == {"Casablanca-Settat", "Rabat-Salé-Kénitra"}
    assert all("value" not in item for item in ranking["series"])


def snapshot_request(labels):
    return ExplainChartRequest(title="Classement", mode="snapshot", start=date(2022, 1, 1), end=date(2022, 12, 31),
                               series=[{"domain": "d", "indicator": "i", "label": label, "geography": label}
                                       for label in labels])


def test_snapshot_ranks_categories_and_fallback_validates():
    labels = ["Casablanca-Settat", "Rabat-Salé-Kénitra", "Région 3", "Souss-Massa"]
    data = [rows([v], start_year=2022, unit="entreprises") for v in (102595, 31000, 4000, 31000)]
    evidence, _ = build_evidence(snapshot_request(labels), data)
    snap = evidence["snapshot"]
    assert snap["highest"]["label"] == "Casablanca-Settat" and snap["lowest"]["label"] == "Région 3"
    assert snap["spread_highest_lowest"]["absolute_change"] == Decimal("98595.00")
    assert evidence["pairs"] == []
    text = deterministic_explanation(evidence)
    assert "Classement" in text and chart_claims_supported(text, evidence), text
    assert not chart_claims_supported("Souss-Massa compte 102 595 entreprises.", evidence)


def test_snapshot_fallback_validates_on_random_rankings():
    generator = random.Random(11)
    for _ in range(100):
        labels = [f"Zone {chr(65 + i)}{i}" for i in range(generator.randint(2, 30))]
        data = [rows([round(generator.uniform(0, 500), generator.choice([0, 1, 2]))], start_year=2022)
                for _ in labels]
        evidence, _ = build_evidence(snapshot_request(labels), data)
        text = deterministic_explanation(evidence)
        assert chart_claims_supported(text, evidence), text


def test_series_mode_still_limited_to_four():
    import pytest
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ExplainChartRequest(title="t", series=[{"domain": "d", "indicator": "i", "label": str(i)} for i in range(5)])
    with pytest.raises(ValidationError):
        ExplainChartRequest(title="t", mode="snapshot",
                            series=[{"domain": "d", "indicator": "i", "label": "a"}])


def test_float_noise_from_gold_is_removed_before_the_llm_sees_it():
    noisy = [9.5999999999999996447286321199499070644378662109375, 12.9000000000000003552713678800500929355621337890625]
    data = rows([Decimal(str(v)) for v in noisy])
    evidence, _ = build_evidence(body(1), [data])
    stats = evidence["series_stats"][0]
    assert str(stats["first"]["value"]) == "9.6"
    assert str(stats["last"]["value"]) == "12.9"
    assert "9.59999" not in chart_explainer.llm_payload(evidence)
    assert chart_explainer._decimal(Decimal("100.000")) == Decimal("100")
    assert str(chart_explainer._decimal(Decimal("100.000"))) == "100"
    assert chart_claims_supported("Le taux passe de 9,6 % à 12,9 %.", evidence)
