"""Parcours d'accompagnement : plan, API et synthèse (sans base ni LLM)."""

import itertools

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import journey
from app.finance import ScenarioRequest, run_scenarios

PORTEUR = {"region": "Souss-Massa", "sector": "commerce"}
DIPLOME = {"diploma": "Ayant un diplôme: Niveau supérieur", "setting": "Urbain",
           "age_group": "15 - 24", "sex": "Féminin"}


def client():
    app = FastAPI()
    app.include_router(journey.router)
    return TestClient(app)


def all_contexts(profile):
    fields = journey.PROFILES[profile]["fields"]
    for values in itertools.product(*(list(f["options"]) for f in fields)):
        yield journey.JourneyContext(**dict(zip((f["key"] for f in fields), values)))


@pytest.mark.parametrize("profile", ["porteur", "diplome"])
def test_every_context_produces_valid_explain_chart_requests(profile):
    count = 0
    for context in all_contexts(profile):
        plan = journey.build_plan(profile, context)
        assert plan.questions, "chaque profil a des questions guidées"
        assert {q.step for q in plan.questions} >= {"diagnostic", "questions"}
        assert len({q.id for q in plan.questions}) == len(plan.questions)
        for question in plan.questions:
            assert 1 <= len(question.request.series) <= 4
            assert question.limits, "chaque réponse annonce ses limites"
        count += 1
    assert count > 1


def test_porteur_questions_follow_region_and_sector():
    plan = journey.build_plan("porteur", journey.JourneyContext(**PORTEUR))
    series = [s for q in plan.questions for s in q.request.series]
    assert any(s.geography == "Souss-Massa" for s in series)
    assert any(s.sector == "commerce" for s in series)
    assert any(s.category == "Agadir | (GR) GENERAL" for s in series)
    assert plan.scenario == "simulation"
    assert plan.context_labels == {"Région du projet": "Souss-Massa", "Secteur d'activité": "Commerce"}


def test_diplome_scenario_compares_urban_and_rural_for_the_same_diploma():
    plan = journey.build_plan("diplome", journey.JourneyContext(**DIPLOME))
    scenario = [q for q in plan.questions if q.step == "scenario"]
    assert len(scenario) == 1
    assert [s.category for s in scenario[0].request.series] == [
        "Ayant un diplôme: Niveau supérieur | Urbain", "Ayant un diplôme: Niveau supérieur | Rural"]


def test_unknown_context_value_is_refused():
    with pytest.raises(ValueError):
        journey.build_plan("porteur", journey.JourneyContext(region="Atlantis", sector="commerce"))
    response = client().post("/api/journey/plan", json={"profile": "porteur",
                                                       "context": {"region": "Atlantis", "sector": "commerce"}})
    assert response.status_code == 422


def test_profiles_endpoint_lists_both_profiles_with_choices():
    body = client().get("/api/journey/profiles").json()
    assert [item["id"] for item in body["items"]] == ["porteur", "diplome"]
    regions = body["items"][0]["fields"][0]["options"]
    assert len(regions) == 12 and {"value": "Fes-Meknes", "label": "Fès-Meknès"} in regions


def test_plan_endpoint_returns_requests_accepted_by_explain_chart():
    from app.assistant.chart_explainer import ExplainChartRequest
    body = client().post("/api/journey/plan", json={"profile": "diplome", "context": DIPLOME}).json()
    for question in body["questions"]:
        ExplainChartRequest.model_validate(question["request"])


def fake_result(label, first, last, unit="%"):
    return {"answer": "**En bref** : le taux baisse.\n\n**Ce qui ressort** : détail.",
            "provider": "openrouter",
            "stats": [{"label": label, "unit": unit, "first": {"period": "2016-01-01", "value": first},
                       "last": {"period": "2025-10-01", "value": last},
                       "change_over_window": {"absolute_change": last - first, "relative_change_pct": None}}],
            "sources": [{"label": "Taux de chômage", "url": "https://data.gov.ma/data/fr/dataset/x"}],
            "warnings": ["Corrélation calculée sur peu de points communs : à lire avec prudence."]}


def test_summary_collects_answers_figures_sources_and_limits():
    request = journey.SummaryRequest(profile="diplome", context=journey.JourneyContext(**DIPLOME), answers=[
        {"question_id": "diplome-niveau", "result": fake_result("Diplôme de niveau supérieur", 24.5, 19.5)},
        {"question_id": "diplome-age", "result": fake_result("15 à 24 ans", 38.0, 36.5)},
    ])
    summary = journey.build_summary(request)
    assert [s["question_id"] for s in summary["sections"]] == ["diplome-niveau", "diplome-age"]
    assert summary["sections"][0]["answer"] == "le taux baisse."
    assert summary["sections"][0]["figures"][0]["value_text"] == "19,5"
    assert summary["sources"] == [{"url": "https://data.gov.ma/data/fr/dataset/x", "label": "Taux de chômage"}]
    assert any("peu de points" in item for item in summary["limits"])
    assert len(summary["unanswered"]) == 4
    markdown = summary["markdown"]
    assert markdown.startswith("# Synthèse Beyond Numbers · Jeune diplômé")
    assert "## Sources (data.gov.ma)" in markdown and "## Et maintenant ?" in markdown


def test_summary_includes_simulation_for_porteur_and_rejects_foreign_question():
    simulation = run_scenarios(ScenarioRequest.model_validate({"assumptions": {
        "initial_investment": 10000, "sale_price": 100, "monthly_units": 100, "fixed_costs": 3000,
        "variable_cost_per_unit": 40, "initial_working_capital": 2000, "owner_contribution": 12000,
        "horizon_months": 12}}))
    body = {"profile": "porteur", "context": PORTEUR, "answers": [],
            "simulation": simulation.model_dump(mode="json")}
    summary = client().post("/api/journey/summary", json=body).json()
    assert [line.split(" :")[0] for line in summary["simulation"]] == ["Défavorable", "Central", "Favorable"]
    assert "## Rentabilité du projet (vos hypothèses)" in summary["markdown"]
    body["answers"] = [{"question_id": "diplome-niveau", "result": {}}]
    assert client().post("/api/journey/summary", json=body).status_code == 422


def test_short_answer_skips_heading_of_deterministic_fallback():
    text = "**Résumé chiffré**\n\n- **IPC national** : 100 → 120."
    assert journey._short_answer(text) == "- IPC national : 100 → 120."
