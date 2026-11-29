import csv
import asyncio
import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException

from app.assistant import service
from app.assistant.api import _sessions
from app.assistant.rag import build_corpus, build_index, retrieve
from app.assistant.routing import route_intent
from app.config import Settings
from app.finance import ScenarioRequest
from app.main import create_app


def test_router_classifies_core_requests():
    assert route_intent("Compare Rabat et Casablanca") == "comparison"
    assert route_intent("Combien d'entreprises à Rabat en 2022 ?") == "observation"
    assert route_intent("Explique la définition de l'indicateur") == "documentary"
    assert route_intent("Quelle prévision donne le modèle ?") == "ml_result"
    assert route_intent("Simule mon chiffre d'affaires") == "finance_simulation"
    assert route_intent("Simule mon projet avec ces hypothèses") == "finance_simulation"
    assert route_intent("Quelle est la meilleure recette ?") == "out_of_scope"


def test_rag_builds_only_official_provenance(tmp_path):
    source = tmp_path / "snapshot.csv"
    fields = ["indicator_code", "indicator_label", "indicator_definition", "grain", "starts_on",
              "region_code", "region_label", "sector_code", "sector_label", "status", "value", "unit",
              "source_locator", "source_resource_id", "dataset_id", "dataset_version_id", "catalog_url",
              "resource_url", "producer", "license", "sha256", "transform_version"]
    row = {field: "" for field in fields}
    row.update({"indicator_code": "sample", "indicator_label": "Indicateur test",
                "indicator_definition": "Définition extraite des métadonnées officielles.",
                "grain": "year", "starts_on": "2022-01-01", "region_code": "r1",
                "region_label": "Région test", "status": "observed", "value": "17",
                "unit": "unité", "source_locator": "Feuille!A1", "source_resource_id": "id1",
                "dataset_id": "dataset1", "dataset_version_id": "v1",
                "catalog_url": "https://www.data.gov.ma/catalogue/test",
                "resource_url": "https://data.gov.ma/resource/test", "producer": "Source officielle",
                "license": "ODbL", "sha256": "abc", "transform_version": "t1"})
    with source.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)
    corpus_path, index_path = tmp_path / "corpus.jsonl", tmp_path / "index.joblib"
    corpus = build_corpus(source, corpus_path)
    assert len(corpus) == 2  # one definition passage and one observation passage
    assert all(item["resource_url"].endswith("/test") for item in corpus)
    assert build_index(corpus_path, index_path) == 2
    assert retrieve("Région test", index_path)[0]["value"] == "17"
    assert all(item["period"] == "2022" for item in corpus)


def test_rag_rejects_external_source(tmp_path):
    source = tmp_path / "snapshot.csv"
    fields = ["indicator_code", "indicator_label", "grain", "starts_on", "region_code", "region_label",
              "sector_code", "sector_label", "status", "value", "unit", "source_locator",
              "source_resource_id", "dataset_id", "dataset_version_id", "catalog_url", "resource_url",
              "producer", "license", "sha256", "transform_version"]
    row = {field: "" for field in fields}
    row.update({"indicator_code": "x", "starts_on": "2022-01-01", "region_code": "r", "region_label": "R",
                "status": "observed", "value": "1", "source_resource_id": "x", "dataset_id": "x",
                "dataset_version_id": "x", "catalog_url": "https://example.com", "resource_url": "https://example.com/x"})
    with source.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerow(row)
    with pytest.raises(ValueError, match="Source RAG interdite"):
        build_corpus(source, tmp_path / "corpus.jsonl")


def test_numeric_claim_checker_rejects_unsupported_numbers():
    assert service._numeric_claims_supported("La valeur observée est 42.", {"value": "42"}, [])
    assert not service._numeric_claims_supported("La valeur observée est 43.", {"value": "42"}, [])
    assert service._numeric_claims_supported("La valeur est 102 595.", {"value": "102595"}, [])
    assert not service._numeric_claims_supported("La valeur est 102,595.", {"value": "102595"}, [])
    assert service._numeric_claims_supported("La marge est 0,95.", {"value": "0.95"}, [])
    assert not service._numeric_claims_supported(
        "Les données ont été collectées le 1er janvier 2022.",
        {"observations": [{"grain": "year"}]}, [{"period": "2022"}],
    )


def test_explicit_unavailable_indicator_does_not_fall_back_to_cnss():
    catalog = [{"label": "Entreprises déclarantes CNSS", "code": "cnss_declarants"}]
    assert service._unsupported_indicator_query("Quelle est la valeur du chômage ?", catalog)
    assert not service._unsupported_indicator_query("Combien d'entreprises déclarantes CNSS ?", catalog)


def test_official_snapshot_fallback_answers_and_compares_real_values(monkeypatch):
    async def run():
        async def unavailable(settings):
            raise HTTPException(503, "db unavailable")
        monkeypatch.setattr(service.data_tools, "_connect", unavailable)
        monkeypatch.setattr(service, "generate", lambda *args: "Les valeurs CNSS observées sont 102595 et 26325.")
        settings = Settings()
        observation = await service.answer(
            "Combien d'entreprises déclarantes CNSS en 2022 à Casablanca-Settat ?", [], settings
        )
        assert observation["tool"] == "official_observation_lookup"
        assert observation["tool_result"]["observations"][0]["value"] == 102595
        assert observation["sources"][0]["resource_url"].startswith("https://data.gov.ma/")
        assert any("snapshot DVC" in warning for warning in observation["warnings"])

        comparison = await service.answer(
            "Compare les régions Casablanca-Settat et Rabat-Salé-Kénitra pour l'indicateur CNSS.", [], settings
        )
        assert comparison["tool"] == "official_data_comparison"
        assert len(comparison["tool_result"]["observations"]) == 2
    asyncio.run(run())


def test_finance_calls_deterministic_service_and_labels_hypotheses(monkeypatch):
    async def run():
        monkeypatch.setattr(service, "generate", lambda *args: "Les résultats sont fournis par le calcul.")
        settings = Settings(_env_file=None)
        scenario = ScenarioRequest.model_validate({"assumptions": {"initial_investment": 1000, "sale_price": 10,
                "monthly_units": 10, "fixed_costs": 20, "variable_cost_per_unit": 2, "horizon_months": 2}})
        result = await service.answer("Simule mon chiffre d'affaires", [], settings, scenario)
        assert result["tool"] == "deterministic_finance_simulator"
        assert result["tool_result"]["simulation_type"] == "user_hypotheses_deterministic_scenarios"
        assert result["warnings"]
    asyncio.run(run())


def test_unsupported_generated_number_uses_tool_fallback(monkeypatch):
    async def run():
        async def evidence(*args):
            return ({"observations": [{"entity_label": "Test", "value": "42", "unit": "entreprises",
                                      "starts_on": date(2022, 1, 1)}],
                     "indicator": {"label": "CNSS"}}, [], [], "official_observation_lookup")
        monkeypatch.setattr(service, "_resolve_evidence", evidence)
        monkeypatch.setattr(service, "generate", lambda *args: "La région compte 999 entreprises.")
        response = await service.answer("Combien en région Test ?", [], Settings(_env_file=None))
        assert "999" not in response["answer"]
        assert any("numérique" in item for item in response["warnings"])
    asyncio.run(run())


def test_chat_endpoint_contract_and_history(monkeypatch):
    async def fake_answer(message, history, settings, simulation=None):
        return {"answer": "Aucune prévision validée.", "intent": "ml_result", "provider": "ollama",
                "model": "qwen2.5:7b", "tool": "validated_ml_status",
                "tool_result": {"state": "experimental_no_model"}, "sources": [], "warnings": []}
    monkeypatch.setattr("app.assistant.api.answer", fake_answer)
    app = create_app(probe=lambda settings: None)
    _sessions.clear()
    with TestClient(app) as client:
        result = client.post("/api/assistant/chat", json={"session_id": "test-session", "message": "prévision ?"})
        assert result.status_code == 200
        assert result.json()["tool_result"]["state"] == "experimental_no_model"
        assert _sessions["test-session"][-1]["content"] == "Aucune prévision validée."
