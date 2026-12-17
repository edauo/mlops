"""Parcours « Mon parcours » dans Streamlit, avec une API simulée."""

from streamlit.testing.v1 import AppTest

SCRIPT = '''
import streamlit as st
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import journey
from app.finance import ScenarioRequest, run_scenarios
from frontend.journey import journey_page

app = FastAPI()
app.include_router(journey.router)
client = TestClient(app)
CALLS = st.session_state.setdefault("calls", [])


def explain(body):
    return {"answer": "**En bref** : la série évolue.", "provider": "openrouter",
            "stats": [{"label": s["label"], "unit": "%", "first": {"period": "2016-01-01", "value": 10.0},
                       "last": {"period": "2025-10-01", "value": 12.5},
                       "change_over_window": {"absolute_change": 2.5}} for s in body["series"]],
            "sources": [{"label": "Source HCP", "url": "https://data.gov.ma/data/fr/dataset/x"}],
            "warnings": []}


def api(path, params=None, body=None, timeout=10):
    CALLS.append(path)
    if path.startswith("journey/profiles"):
        return client.get("/api/journey/profiles").json()
    if path.startswith("journey/"):
        response = client.post("/api/" + path, json=body)
        assert response.status_code == 200, response.text
        return response.json()
    if path == "finance/simulate":
        return run_scenarios(ScenarioRequest.model_validate(body)).model_dump(mode="json")
    raise AssertionError(path)


def safe_api(path, params=None, body=None, timeout=10):
    CALLS.append(path)
    if path == "assistant/explain-chart":
        return explain(body)
    if path == "gold/timeseries":
        return {"items": [{"starts_on": "2024-01-01", "value": 10}, {"starts_on": "2025-01-01", "value": 12}]}
    return None


journey_page(api, safe_api, lambda kicker, title, description=None: st.header(title))
'''


def button(ui, label):
    return next(item for item in ui.button if item.label == label)


def test_diplome_journey_from_profile_to_summary():
    ui = AppTest.from_string(SCRIPT, default_timeout=30).run()
    assert not ui.exception
    ui.radio(key="journey-profile").set_value("diplome").run()
    button(ui, "Préparer mon parcours").click().run()
    assert not ui.exception
    assert [tab.label for tab in ui.tabs] == ["2 · Diagnostic", "3 · Questions guidées", "4 · Scénario", "5 · Synthèse"]
    button(ui, "Répondre aux 2 questions").click().run()
    assert not ui.exception
    assert any(metric.value == "12,5 %" for metric in ui.metric)
    button(ui, "Composer ma synthèse").click().run()
    assert not ui.exception
    assert any("Synthèse Beyond Numbers · Jeune diplômé" in item.value for item in ui.markdown)
    assert ui.session_state["calls"].count("assistant/explain-chart") == 2


def test_porteur_journey_runs_the_simulation_and_keeps_it_in_the_summary():
    ui = AppTest.from_string(SCRIPT, default_timeout=30).run()
    button(ui, "Préparer mon parcours").click().run()
    button(ui, "Simuler les trois scénarios").click().run()
    assert not ui.exception
    assert len(ui.dataframe) == 1
    button(ui, "Composer ma synthèse").click().run()
    assert any("Rentabilité du projet" in item.value for item in ui.markdown)
