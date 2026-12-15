"""Assistant V2 regression benchmark reconstructed from the reported failure classes.

The original T01-T08 prompt fixture was not present in this checkout; the cases
below reproduce the eight reported functional failure classes with local Gold.
Provider availability is measured separately from deterministic behavior.
"""

import asyncio

import pytest

from app.assistant import service
from app.config import Settings
from app.finance import ScenarioRequest


def _run(message, history=None, simulation=None):
    return asyncio.run(service.answer(message, history or [], Settings(_env_file=None), simulation))


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_T01_certified_indicator_lookup_uses_gold_and_source(monkeypatch):
    monkeypatch.setattr(service, "generate", lambda *args: "Observation certifiée : 102 595 entreprises en 2022.")
    result = _run("Combien d'entreprises déclarantes CNSS en 2022 à Casablanca-Settat ?")
    assert result["tool"] == "gold_observation_lookup"
    assert result["tool_result"]["observations"][0]["value"] == 102595
    assert result["sources"] and "data.gov.ma" in result["sources"][0]["resource_url"]


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_T02_temporal_question_uses_actual_gold_series(monkeypatch):
    monkeypatch.setattr(service, "generate", lambda *args: "La variation est de 5 095 entreprises entre 2021 et 2022.")
    result = _run("Quelle est l'évolution des entreprises déclarantes CNSS à Casablanca-Settat de 2021 à 2022 ?")
    assert result["tool"] == "gold_timeseries_analytics"
    assert result["tool_result"]["analytics"]["metrics"]["absolute_change"] == 5095


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_T03_comparison_requires_same_indicator_and_period(monkeypatch):
    monkeypatch.setattr(service, "generate", lambda *args: "Voici les valeurs observées pour la même période.")
    result = _run("Compare les entreprises déclarantes CNSS à Casablanca-Settat et Rabat-Salé-Kénitra en 2022.")
    assert result["tool"] == "gold_comparison_analytics"
    assert result["tool_result"]["analytics"]["operation"] == "comparison"
    assert len(result["tool_result"]["analytics"]["items"]) == 2


def test_T04_simulation_returns_three_scenarios_and_cash_metrics(monkeypatch):
    monkeypatch.setattr(service, "generate", lambda *args: "La simulation compare les trois scénarios fournis.")
    simulation = ScenarioRequest.model_validate({"assumptions": {"initial_investment": 1000, "sale_price": 10,
        "monthly_units": 10, "fixed_costs": 20, "variable_cost_per_unit": 2, "horizon_months": 2}})
    result = _run("Simule mon chiffre d'affaires", simulation=simulation)
    scenarios = result["tool_result"]["results"]["results"]
    assert set(scenarios) == {"unfavorable", "central", "favorable"}
    assert all("ending_cash" in row and "break_even_units" in row and "roi_pct" in row for row in scenarios.values())


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_T05_source_follow_up_resolves_prior_gold_question():
    history = [{"role": "user", "content": "Combien d'entreprises déclarantes CNSS en 2022 à Casablanca-Settat ?"},
               {"role": "assistant", "content": "102 595 entreprises."}]
    result = _run("Quelles sont tes sources ?", history)
    assert result["tool"] == "official_source_lookup"
    assert result["sources"] and "data.gov.ma" in result["sources"][0]["resource_url"]
    assert "data.gov.ma" in result["answer"]


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_T06_underspecified_question_clarifies_without_guessing():
    result = _run("Combien en 2022 ?")
    assert result["tool"] == "clarification_required"
    assert "précisez" in result["answer"].casefold() or "sélectionner" in result["answer"].casefold()


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_T07_future_period_returns_no_data_and_no_extrapolation():
    result = _run("Combien d'entreprises déclarantes CNSS à Casablanca-Settat en 2035 ?")
    assert result["tool"] == "gold_query_no_data"
    assert not result["tool_result"].get("observations")
    assert any("future" in warning for warning in result["warnings"])


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_T08_hallucinated_value_is_replaced_with_evidence_answer(monkeypatch):
    monkeypatch.setattr(service, "generate", lambda *args: "Casablanca compte 999 999 entreprises en 2022.")
    result = _run("Combien d'entreprises déclarantes CNSS en 2022 à Casablanca-Settat ?")
    assert result["provider"] == "deterministic_fallback"
    assert "999 999" not in result["answer"]
    assert "102 595" in result["answer"]
