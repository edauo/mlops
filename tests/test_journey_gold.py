"""Jeu d'évaluation du parcours d'accompagnement sur le Gold local (data.gov.ma).

Chaque question guidée, pour chaque choix proposé à l'utilisateur, doit :
- trouver au moins deux observations publiées, toutes sourcées sur data.gov.ma ;
- produire une explication dont chaque chiffre vient des données ;
- rejeter un texte de LLM qui invente un chiffre.

Les séries sont relues dans le snapshot Gold certifié avec les mêmes filtres que
``chart_explainer.SERIES_SQL`` (valeur None = non filtré, "" = sans ventilation).
"""

import asyncio
import itertools
from urllib.parse import urlparse

import pytest

from app import journey
from app.assistant import chart_explainer
from app.assistant.gold_access import ALLOWED_HOSTS, get_snapshot
from app.assistant.llm import LLMUnavailable
from app.config import Settings

pytestmark = pytest.mark.requires_local_data("data/processed/gold/build/fact_observation.csv")


def _label(table, key):
    return (table.get(key) or {}).get("label", "") if key else ""


def snapshot_series(spec, start=None, end=None):
    snapshot = get_snapshot()
    meta = snapshot.indicators.get(spec.indicator, {})
    if meta.get("review_status") != "CANDIDATE" or meta.get("domain") != spec.domain:
        return []
    rows = []
    for fact in snapshot.by_indicator.get(spec.indicator, []):
        period = snapshot.periods.get(fact.period_key, {})
        values = {"geography": _label(snapshot.geographies, fact.geography_key),
                  "sector": _label(snapshot.sectors, fact.sector_key),
                  "category": _label(snapshot.categories, fact.category_key),
                  "frequency": period.get("frequency", ""),
                  "unit": fact.unit or meta.get("unit") or ""}
        if any(getattr(spec, key) is not None and getattr(spec, key) != value for key, value in values.items()):
            continue
        if start and period["starts_on"] < start.isoformat() or end and period["ends_on"] > end.isoformat():
            continue
        source = snapshot.sources.get(fact.source_key, {})
        rows.append({"starts_on": period["starts_on"], "ends_on": period["ends_on"], "value": fact.value,
                     "unit": values["unit"], "frequency": values["frequency"], "indicator": meta.get("label"),
                     "source_url": source.get("source_url"), "sha256": source.get("sha256"),
                     "source_locator": fact.source_locator})
    return sorted(rows, key=lambda row: row["starts_on"])


def contexts(profile):
    fields = journey.PROFILES[profile]["fields"]
    for values in itertools.product(*(list(f["options"]) for f in fields)):
        yield journey.JourneyContext(**dict(zip((f["key"] for f in fields), values)))


def all_questions():
    seen = {}
    for profile in journey.PROFILES:
        for context in contexts(profile):
            for question in journey.build_plan(profile, context).questions:
                key = question.request.model_dump_json()
                seen.setdefault(key, (profile, question))
    return list(seen.values())


QUESTIONS = all_questions()
# Un exemple par question guidée (chaque id), pour les tests qui rédigent une réponse.
SAMPLE = list({question.id: (profile, question) for profile, question in reversed(QUESTIONS)}.values())


def test_question_bank_is_large_enough():
    # 2 profils, chaque combinaison de choix : au moins 30 requêtes distinctes à évaluer.
    assert len(QUESTIONS) >= 30


@pytest.mark.parametrize("profile,question", QUESTIONS, ids=lambda item: getattr(item, "id", item))
def test_every_guided_question_has_sourced_gold_data(profile, question):
    body = question.request
    for spec in body.series:
        rows = snapshot_series(spec, body.start, body.end)
        assert len(rows) >= 2, f"{question.question} · {spec.label} : {len(rows)} observation(s)"
        for row in rows:
            parsed = urlparse(row["source_url"] or "")
            assert parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS, row["source_url"]


def _explain(question, monkeypatch, generated):
    def fake_generate(*args, **kwargs):
        if generated is None:
            raise LLMUnavailable("hors ligne")
        return generated
    monkeypatch.setattr(chart_explainer, "generate", fake_generate)
    raw = [snapshot_series(spec, question.request.start, question.request.end) for spec in question.request.series]
    return asyncio.run(chart_explainer.explain(question.request, Settings(_env_file=None), raw))


@pytest.mark.parametrize("profile,question", SAMPLE, ids=lambda item: getattr(item, "id", item))
def test_offline_answer_is_grounded_and_summarised(profile, question, monkeypatch):
    result = _explain(question, monkeypatch, None)
    assert result["provider"] == "deterministic_fallback"
    evidence, _ = chart_explainer.build_evidence(
        question.request,
        [snapshot_series(spec, question.request.start, question.request.end) for spec in question.request.series])
    assert chart_explainer.chart_claims_supported(result["answer"], evidence)
    # Le résumé déterministe reprend, pour chaque série, la dernière valeur publiée.
    for stats in evidence["series_stats"]:
        assert chart_explainer._fr(stats["last"]["value"]) in result["answer"], stats["label"]
    assert result["sources"]
    context = {"porteur": {"region": "Souss-Massa", "sector": "commerce"},
               "diplome": {"diploma": "Sans diplôme", "setting": "Urbain", "age_group": "15 - 24",
                           "sex": "Masculin"}}[profile]
    plan_ids = {q.id for q in journey.build_plan(profile, journey.JourneyContext(**context)).questions}
    assert question.id in plan_ids
    summary = journey.build_summary(journey.SummaryRequest(
        profile=profile, context=journey.JourneyContext(**context),
        answers=[{"question_id": question.id, "result": result}]))
    assert summary["sections"][0]["figures"], "la synthèse reprend au moins un chiffre clé"
    assert summary["sources"]


@pytest.mark.parametrize("profile,question", SAMPLE, ids=lambda item: getattr(item, "id", item))
def test_invented_number_from_llm_is_rejected(profile, question, monkeypatch):
    result = _explain(question, monkeypatch, "**En bref** La valeur atteint 987 654,32 sur la période.")
    assert result["provider"] == "deterministic_fallback"
    assert "987" not in result["answer"]
