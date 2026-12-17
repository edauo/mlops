"""Focused regression and functional tests for the Assistant V2 contract."""

import asyncio
import csv

import pytest

from app.assistant import service
from app.assistant.analytics_engine import (
    IncompatibleSeries,
    compare,
    compare_ratio,
    descriptive,
    time_series,
)
from app.assistant.conversation_memory import resolve_follow_up
from app.assistant.evidence_validator import numeric_claims_supported
from app.assistant.gold_access import get_snapshot
from app.assistant.query_understanding import understand
from app.assistant.rag import build_corpus, build_index, retrieve
from app.config import Settings


def test_query_understanding_routes_and_extracts_slots():
    plan = understand("Compare les entreprises déclarantes CNSS à Casablanca-Settat en 2022")
    assert plan.intent == "comparison"
    assert plan.period == "2022"
    assert plan.operation == "compare"
    trend = understand("Évolution du chômage à Rabat de 2020 à 2022")
    assert trend.intent == "trend"
    assert trend.period == "2020-2022"


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_gold_snapshot_has_expected_complete_fact_count_and_dimensions():
    snapshot = get_snapshot()
    assert sum(len(rows) for rows in snapshot.by_indicator.values()) == 365654
    assert len(snapshot.indicators) == 147
    assert len(snapshot.entities("region")) == 25
    assert len(snapshot.entities("sector")) == 32


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_gold_returns_certified_cnss_observation_with_source():
    snapshot = get_snapshot()
    region = next(item for item in snapshot.entities("region")
                  if item["label"] == "Casablanca-Settat" and item["code"].startswith("CNSS-2022:"))
    rows = snapshot.observations("region", [region["code"]], "CNSS:entreprises_declarantes", period="2022")
    assert len(rows) == 1
    assert rows[0]["value"] == 102595
    assert rows[0]["unit"] == "entreprises"
    assert rows[0]["source"]["resource_url"].startswith("https://data.gov.ma/")
    assert rows[0]["source_origin"] == "dvc_official_snapshot"


def test_comparison_growth_ratio_and_descriptive_metrics_are_deterministic():
    rows = [
        {"indicator_code": "x", "entity_label": "A", "value": 20, "unit": "u", "starts_on": "2022-01-01"},
        {"indicator_code": "x", "entity_label": "B", "value": 10, "unit": "u", "starts_on": "2022-01-01"},
    ]
    assert compare(rows)["absolute_difference"] == 10
    assert compare_ratio(rows)["value"] == 2
    assert descriptive(rows)["mean"] == 15
    series = [{**rows[0], "starts_on": __import__("datetime").date(2021, 1, 1), "value": 10},
              {**rows[0], "starts_on": __import__("datetime").date(2022, 1, 1), "value": 15}]
    assert time_series(series)["metrics"]["relative_change_pct"] == 50
    with pytest.raises(IncompatibleSeries):
        compare([{**rows[0], "unit": "u"}, {**rows[1], "unit": "%"}])


def test_memory_resolves_follow_up_period_and_source_request():
    history = [{"role": "user", "content": "Combien d'entreprises CNSS à Casablanca en 2022 ?"}]
    resolved, state = resolve_follow_up("Et en 2021 ?", history)
    assert "2021" in resolved
    assert "2022" not in resolved
    assert state["period"] == "2021"
    _, sources = resolve_follow_up("Quelles sont tes sources ?", history)
    assert sources["operation"] == "source_lookup"
    assert sources["previous_question"] == history[0]["content"]


def test_numeric_validator_rejects_unsupported_claims():
    evidence = {"entity_universe": ["Casablanca-Settat", "Rabat-Sale-Kenitra"],
                "observations": [{"value": 102595, "unit": "entreprises", "starts_on": "2022-01-01",
                                  "entity_label": "Casablanca-Settat"}]}
    assert numeric_claims_supported("102 595 entreprises en 2022", evidence)
    assert not numeric_claims_supported("102 596 entreprises en 2022", evidence)
    assert not numeric_claims_supported("102 595 entreprises en 2023", evidence)
    assert not numeric_claims_supported("Rabat-Sale-Kenitra compte 102 595 entreprises en 2022", evidence)


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_real_gold_query_answer_is_grounded_and_source_is_returned(monkeypatch):
    monkeypatch.setattr(service, "generate", lambda *args: "Les données indiquent 102 595 entreprises en 2022.")
    response = asyncio.run(service.answer(
        "Combien d'entreprises déclarantes CNSS en 2022 à Casablanca-Settat ?", [], Settings(_env_file=None)
    ))
    assert response["tool"] == "gold_observation_lookup"
    assert response["intent"] == "observation"
    assert response["tool_result"]["observations"][0]["value"] == 102595
    assert response["sources"][0]["resource_url"].startswith("https://data.gov.ma/")
    assert "102 595" in response["answer"]


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_follow_up_year_executes_gold_series_query(monkeypatch):
    monkeypatch.setattr(service, "generate", lambda *args: "Les résultats proviennent des observations Gold.")
    history = [{"role": "user", "content": "Combien d'entreprises déclarantes CNSS à Casablanca-Settat en 2022 ?"},
               {"role": "assistant", "content": "102 595 entreprises."}]
    result = asyncio.run(service.answer("Et en 2021 ?", history, Settings(_env_file=None)))
    assert result["tool_result"]["period_requested"] == "2021"
    assert result["tool_result"]["observations"][0]["starts_on"].year == 2021


@pytest.mark.requires_local_data("data/processed/gold/build/dim_indicator.csv")
def test_future_period_is_reported_as_missing_without_extrapolation(monkeypatch):
    result = asyncio.run(service.answer(
        "Combien d'entreprises déclarantes CNSS à Casablanca-Settat en 2035 ?", [], Settings(_env_file=None)
    ))
    assert result["tool"] == "gold_query_no_data"
    assert not result["tool_result"].get("observations")
    assert any("future" in warning for warning in result["warnings"])


def test_rag_indexes_official_provenance_only(tmp_path):
    source = tmp_path / "snapshot.csv"
    fields = ["indicator_code", "indicator_label", "indicator_definition", "grain", "starts_on",
              "region_code", "region_label", "sector_code", "sector_label", "status", "value", "unit",
              "source_locator", "source_resource_id", "dataset_id", "dataset_version_id", "catalog_url",
              "resource_url", "producer", "license", "sha256", "transform_version"]
    row = {field: "" for field in fields}
    row.update({"indicator_code": "sample", "indicator_label": "Indicateur test",
                "indicator_definition": "Définition officielle publiée dans les métadonnées.",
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
    assert any(item["kind"] == "indicator_definition" for item in corpus)
    assert build_index(corpus_path, index_path) == len(corpus)
    assert retrieve("Définition indicateur test", index_path)


def test_llm_status_requires_the_configured_model(monkeypatch):
    import io as _io
    import json as _json

    from app.assistant import llm
    from app.config import Settings

    listing = {"data": [{"id": "vendor/model-a"}, {"id": "vendor/model-b:free"}]}

    class _Response(_io.BytesIO):
        status = 200

    monkeypatch.setattr(llm, "urlopen", lambda *args, **kwargs: _Response(_json.dumps(listing).encode()))
    base = {"llm_provider": "openai_compatible", "llm_base_url": "https://example.invalid/v1"}
    assert llm.check_provider(Settings(**base, llm_model="vendor/model-b:free"))
    assert not llm.check_provider(Settings(**base, llm_model="vendor/model-a:free"))
