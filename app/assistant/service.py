"""Gold-grounded assistant orchestration with deterministic analytics and guarded generation."""

from __future__ import annotations

import asyncio
import json
import re
from datetime import date
from pathlib import Path

from app.assistant import gold_access as data_tools
from app.assistant.analytics_engine import IncompatibleSeries, compare, compare_ratio, descriptive, rank, time_series
from app.assistant.conversation_memory import resolve_follow_up
from app.assistant.evidence_validator import numeric_claims_supported
from app.assistant.llm import LLMUnavailable, generate
from app.assistant.query_understanding import QueryPlan, normalize, understand
from app.assistant.rag import retrieve
from app.config import Settings
from app.finance import ScenarioRequest, run_scenarios


SYSTEM_PROMPT = """Tu es l'assistant d'analyse économique de Beyond Numbers. Explique en français simplement et clairement.
Utilise uniquement les preuves structurées et les passages officiels fournis. Les données externes autorisées viennent de data.gov.ma.
N'invente aucune donnée, période, source, calcul ou causalité. Distingue observations, calculs et hypothèses.
Les résultats du simulateur sont des scénarios déterministes fondés sur les hypothèses utilisateur, jamais une prévision.
Présente l'unité, la période et la provenance des chiffres. Si une donnée manque ou si la série est incompatible, dis-le clairement.
Pour un taux exprimé en %, exprime une différence absolue en points de pourcentage et distingue-la d'une variation relative en %.
Reprends exactement les valeurs numériques fournies sans les arrondir. Une seule période ne permet pas de conclure à une tendance.
Le contexte de conversation sert à résoudre les références, pas à remplacer les preuves."""

STOP_WORDS = {"combien", "quelle", "quelles", "quel", "est", "sont", "pour", "dans", "avec", "donne", "moi", "valeur",
              "donnees", "indicateur", "nombre", "taux", "en", "de", "du", "la", "le", "des", "les", "au", "et",
              "sur", "entre", "evolution", "comparaison", "compare", "annee", "region", "regions", "secteur", "secteurs",
              "maroc", "2020", "2021", "2022", "2023", "2024", "2025", "2026"}


def _tokens(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", normalize(text)) if len(word) > 2 and word not in STOP_WORDS}


def _match_entities(message: str, entities: list[dict]) -> list[dict]:
    text = normalize(message)
    matches = []
    for entity in sorted(entities, key=lambda row: len(row["label"]), reverse=True):
        label = normalize(entity["label"])
        if label and re.search(rf"(?<!\w){re.escape(label)}(?!\w)", text):
            matches.append(entity)
        elif label and "|" in label:
            parts = [part.strip() for part in label.split("|") if part.strip()]
            found_parts = True
            for part in parts:
                numeric_range = re.fullmatch(r"(\d{1,2})\s*-\s*(\d{1,2})", part)
                if numeric_range:
                    pattern = rf"(?<!\w){numeric_range.group(1)}\s*-\s*{numeric_range.group(2)}(?!\w)"
                else:
                    pattern = rf"(?<!\w){re.escape(part)}(?!\w)"
                if not re.search(pattern, text):
                    found_parts = False
                    break
            if found_parts:
                matches.append(entity)
        elif label and "-" in label and label.replace("-", " ") in text:
            matches.append(entity)
    return matches


def _match_hcp_categories(message: str, entities: list[dict]) -> list[dict]:
    matches = _match_entities(message, entities)
    text = normalize(message)
    explicit_detail = re.search(r"\b(?:rural|urbain|homme|femme|diplome|diplomes|sexe)\b|\b\d{1,2}\s*[-–]\s*\d{1,2}\b", text)
    if "national" in _tokens(message) and not explicit_detail:
        overall = [item for item in entities
                   if normalize(item.get("label", "")).replace("|", " ").split() == ["ensemble", "national"]]
        if len(overall) == 1:
            return overall
    return matches


def _select_indicator(message: str, catalog: list[dict], dimension: str,
                      domain: str | None = None) -> tuple[dict | None, list[dict]]:
    terms = _tokens(message)
    scored = []
    for item in catalog:
        if item.get("dimension") != dimension or domain and item.get("domain") != domain:
            continue
        label_terms = _tokens(f"{item.get('label', '')} {item.get('code', '')} {item.get('domain', '')}")
        overlap = terms & label_terms
        score = sum(2 if term in _tokens(item.get("label", "")) else 1 for term in overlap)
        code_norm = normalize(item.get("code", ""))
        if code_norm in normalize(message):
            score += 10
        if "cnss" in terms and "cnss" in normalize(item.get("domain", "") + " " + item.get("code", "")):
            score += 4
        if score:
            scored.append((score, item))
    scored.sort(key=lambda pair: (-pair[0], pair[1].get("label", "")))
    if not scored:
        return None, []
    best_score = scored[0][0]
    tied = [item for score, item in scored if score == best_score]
    if best_score < 2 or (len(tied) > 1 and len(terms & _tokens(tied[0].get("label", ""))) < 3):
        return None, [item for _, item in scored[:5]]
    return scored[0][1], [item for _, item in scored[:5]]


def _sources(rows: list[dict]) -> list[dict]:
    found = {}
    for row in rows:
        source = row.get("source")
        if source:
            found[source["resource_url"]] = source
    return list(found.values())


def _period_label(row: dict) -> str:
    value = row.get("starts_on")
    raw = value.isoformat() if hasattr(value, "isoformat") else str(value or "")
    if len(raw) < 7:
        return raw
    year, month = int(raw[:4]), int(raw[5:7])
    frequency = row.get("frequency")
    if frequency == "quarterly" or row.get("grain") == "quarter":
        return f"{year} T{(month - 1) // 3 + 1}"
    if frequency == "monthly" or row.get("grain") == "month":
        return raw[:7]
    return str(year)


def _generation_evidence(evidence: dict) -> dict:
    compact = dict(evidence)
    observations = evidence.get("observations")
    if observations:
        compact["observations"] = [
            {key: row.get(key) for key in ("starts_on", "ends_on", "value", "unit", "frequency",
                                           "entity_label", "category_dimension", "measure_type")}
            for row in observations
        ]
    return compact


async def _resolve_evidence(message: str, plan: QueryPlan, settings: Settings,
                            simulation: ScenarioRequest | None, history: list[dict], memory_state: dict | None = None):
    evidence: dict = {"query_plan": plan.model_dump(), "gold_contract": "published Gold observations"}
    sources: list[dict] = []
    warnings: list[str] = []
    tool = None
    if plan.intent in {"observation", "comparison", "trend", "follow_up", "source_lookup"}:
        requested = message
        if plan.intent == "source_lookup":
            previous = (memory_state or {}).get("query", "") or next(
                (entry.get("content", "") for entry in reversed(history) if entry.get("role") == "user"), "")
            if previous:
                requested = previous
        query_plan = understand(requested, history)
        text = normalize(requested)
        is_hcp = bool(re.search(r"\b(hcp|chomage|chomeur|chomeurs)\b", text))
        domain = "HCP_Chomage" if is_hcp else None
        dimension = "category" if is_hcp else (
            query_plan.aggregation if query_plan.aggregation in {"region", "sector"} else "region")
        catalog = await data_tools.get_catalog(settings, domain=domain)
        indicator, alternatives = _select_indicator(requested, catalog, dimension, domain)
        if not indicator:
            evidence.update({"message": "Je ne peux pas sélectionner un indicateur de façon fiable. Précisez son nom ou son thème.",
                             "indicator_candidates": alternatives,
                             "available_dimensions": ["category"] if is_hcp else ["region", "sector"]})
            tool = "clarification_required"
            return evidence, sources, warnings, tool
        if dimension == "category":
            entities = await data_tools.get_entities(settings, dimension, indicator=indicator["code"], domain=domain)
            candidates = _match_hcp_categories(requested, entities)
            evidence["entity_universe"] = [row["label"] for row in entities]
        else:
            regions = await data_tools.get_entities(settings, "region")
            sectors = await data_tools.get_entities(settings, "sector")
            evidence["entity_universe"] = [row["label"] for row in (regions if dimension == "region" else sectors)]
            candidates = _match_entities(requested, regions if dimension == "region" else sectors)
            if not candidates and dimension == "region":
                candidates = _match_entities(requested, sectors)
                if candidates:
                    dimension = "sector"
        plan.indicator = indicator["code"]
        plan.aggregation = dimension
        if dimension == "region":
            plan.region = ", ".join(item["label"] for item in candidates)
        elif dimension == "sector":
            plan.sector = ", ".join(item["label"] for item in candidates)
        else:
            plan.category = ", ".join(item["label"] for item in candidates)
        plan.period = query_plan.period or plan.period
        if not candidates:
            entity_label = "catégorie" if dimension == "category" else "région" if dimension == "region" else "secteur"
            evidence.update({"message": f"Précisez la {entity_label} à analyser.", "indicator": indicator,
                             "available_entities": entities if dimension == "category" else regions if dimension == "region" else sectors})
            tool = "clarification_required"
            return evidence, sources, warnings, tool
        period = query_plan.period
        if period == "CURRENT":
            period = str(date.today().year)
        is_trend = (query_plan.operation == "trend" or plan.intent == "trend"
                    or query_plan.operation == "compare" and period is not None and "/" in period)
        if dimension == "category" and len(candidates) > 1 and is_trend:
            evidence["message"] = "Choisissez une seule catégorie HCP pour analyser une série temporelle."
            tool = "clarification_required"
            return evidence, sources, warnings, tool
        rows = await data_tools.observations(settings, dimension, [item["code"] for item in candidates],
                                             indicator["code"], period=period,
                                             all_periods=is_trend, domain=domain)
        sources = _sources(rows)
        if not rows:
            evidence.update({"indicator": indicator, "period_requested": period,
                             "message": "Aucune observation Gold ne correspond exactement à ces filtres."})
            tool = "gold_query_no_data"
            period_year = re.match(r"(?:19|20)\d{2}", period or "")
            if period_year and int(period_year.group()) > date.today().year:
                warnings.append("La période demandée est future; aucune valeur n'a été extrapolée.")
            return evidence, sources, warnings, tool
        resolved_labels = sorted({row["entity_label"] for row in rows})
        if dimension == "region":
            plan.region = ", ".join(resolved_labels)
        elif dimension == "sector":
            plan.sector = ", ".join(resolved_labels)
        else:
            plan.category = ", ".join(resolved_labels)
        if plan.intent == "source_lookup":
            evidence.update({"message": "Sources des observations de la question précédente.", "indicator": indicator,
                             "observations": rows, "source_lookup": True})
            tool = "official_source_lookup"
            return evidence, sources, warnings, tool
        result = None
        try:
            if is_trend:
                if len(candidates) != 1:
                    evidence["message"] = "Choisissez une seule région ou un seul secteur pour analyser une série temporelle."
                    tool = "clarification_required"
                    return evidence, sources, warnings, tool
                result = time_series(rows)
                tool = "gold_timeseries_analytics"
            elif plan.operation in {"compare", "rank"} or plan.intent == "comparison":
                result = rank(rows) if plan.operation == "rank" else compare(rows)
                tool = "gold_comparison_analytics"
            elif plan.operation == "ratio":
                result = compare_ratio(rows)
                tool = "gold_ratio_analytics"
            elif plan.operation == "descriptive_stats":
                result = descriptive(rows)
                tool = "gold_descriptive_analytics"
        except IncompatibleSeries as error:
            evidence.update({"indicator": indicator, "observations": rows, "message": str(error)})
            warnings.append("Calcul non exécuté : le grain ou l'unité des observations est incompatible.")
            tool = "gold_analytics_incompatible"
            return evidence, sources, warnings, tool
        if result is None:
            # No analytic operation applies: plain lookup. (Previously a ``try/else``
            # clause, which ran on *every* successful analytic and overwrote the tool.)
            tool = "gold_observation_lookup"
        evidence.update({"dimension": dimension, "indicator": indicator, "observations": rows,
                         "analytics": result, "period_requested": period,
                         "aggregation_rule": indicator.get("aggregation"),
                         "observation_count": len(rows)})
        if indicator.get("aggregation") == "non_additive" and plan.operation in {"ratio", "compare"}:
            warnings.append("Cet indicateur est marqué non additif dans Gold; aucune somme entre catégories n'a été calculée.")
        return evidence, sources, warnings, tool
    if plan.intent == "documentary":
        try:
            passages = retrieve(message, Path(settings.rag_index_path).resolve(), top_k=4,
                                allowed_kinds={"indicator_definition", "metadata", "methodology", "document"})
        except (FileNotFoundError, ValueError, OSError):
            passages = []
        for index, passage in enumerate(passages[:4], start=1):
            sources.append({"label": passage.get("indicator_label", "Document data.gov.ma"),
                            "url": passage["catalog_url"], "resource_url": passage["resource_url"],
                            "period": passage.get("period"), "locator": passage.get("source_locator"),
                            "version": str(passage.get("dataset_version_id", "")), "sha256": passage.get("sha256"),
                            "citation": f"[S{index}]", "text": passage["text"], "origin": "dvc_official_snapshot"})
        evidence["passages"] = passages
        tool = "metadata_rag" if passages else "metadata_rag_no_match"
        return evidence, sources, warnings, tool
    if plan.intent == "finance_simulation":
        if simulation is None:
            evidence["message"] = "Aucune simulation exécutée : les hypothèses financières ne sont pas jointes."
            evidence["required_inputs"] = ["investissement initial", "prix", "volume mensuel", "coûts fixes et variables", "horizon"]
            warnings.append("Aucun calcul financier n'a été exécuté sans hypothèses utilisateur.")
            tool = "finance_inputs_required"
        else:
            result = run_scenarios(simulation)
            evidence.update({"simulation_type": "user_hypotheses_deterministic_scenarios",
                             "assumptions": simulation.assumptions.model_dump(mode="json"),
                             "results": result.model_dump(mode="json")})
            warnings.append("Scénarios déterministes calculés à partir de vos hypothèses; ils ne constituent pas une prévision ni un conseil financier.")
            tool = "deterministic_finance_simulator"
        return evidence, sources, warnings, tool
    if plan.intent == "ml_result":
        evidence["ml_status"] = await data_tools.ml_status(settings)
        tool = "validated_ml_status"
        return evidence, sources, warnings, tool
    evidence["message"] = "Je peux interroger les données Gold certifiées, comparer les séries disponibles, expliquer les métadonnées et exécuter le simulateur avec vos hypothèses."
    return evidence, sources, warnings, "out_of_scope"


def _deterministic_answer(plan: QueryPlan, evidence: dict) -> str:
    if evidence.get("tool") == "clarification_required":
        return evidence.get("message", "Pouvez-vous préciser l'indicateur ou la catégorie à analyser ?")
    if plan.intent == "finance_simulation" and evidence.get("results"):
        results = evidence["results"]["results"]
        summaries = []
        for name in ("unfavorable", "central", "favorable"):
            row = results[name]
            summaries.append(f"{name.capitalize()} : chiffre d'affaires cumulé {row['revenue_total']} MAD, résultat avant impôt {row['result_before_tax_total']} MAD, trésorerie finale {row['ending_cash']} MAD, seuil de rentabilité {row['break_even_units']} unités, retour sur investissement {row['roi_pct']} %. ")
        return "Simulation calculée à partir de vos hypothèses (" + " ".join(summaries) + ") Ce sont des scénarios, pas une prévision."
    if plan.intent == "finance_simulation":
        return "Pour calculer une simulation, joignez les hypothèses financières dans le formulaire associé à la conversation."
    if plan.intent == "source_lookup":
        if evidence.get("passages"):
            return "Sources officielles : " + "; ".join(
                f"{row.get('label', 'Document')} — {row.get('resource_url')} ({row.get('locator') or 'métadonnées'})"
                for row in evidence["passages"])
        if evidence.get("observations"):
            return "Sources des observations : " + "; ".join(
                f"{row['source']['label']} — {row['source']['resource_url']} ({row['source'].get('locator') or 'source Gold'})"
                for row in evidence["observations"])
        return "La provenance de la réponse précédente n'est pas disponible dans cette session."
    if plan.intent == "ml_result":
        return evidence["ml_status"].get("message", "Aucun modèle validé n'est disponible.")
    if evidence.get("message"):
        return evidence["message"]
    if evidence.get("passages"):
        return "Métadonnées et définitions officielles disponibles : " + " ".join(f"{p['citation']} {p['text']}" for p in evidence["passages"])
    analytics = evidence.get("analytics")
    if analytics and analytics.get("operation") == "trend":
        if not analytics.get("metrics"):
            return analytics.get("reason", "La série ne permet pas de calculer une tendance.")
        metrics = analytics["metrics"]
        first = _period_label({"starts_on": metrics["first_period"], "frequency": metrics.get("frequency")})
        last = _period_label({"starts_on": metrics["last_period"], "frequency": metrics.get("frequency")})
        change_unit = metrics.get("absolute_change_unit") or metrics.get("unit") or ""
        return (f"Entre {first} et {last}, la variation observée est de "
                f"{metrics['absolute_change']} {change_unit} ({metrics['relative_change_pct']} % en variation relative).")
    if analytics and analytics.get("operation") == "ratio":
        return (f"Le ratio entre {analytics['numerator']['entity_label']} (numérateur) et "
                f"{analytics['denominator']['entity_label']} (dénominateur) est {analytics['value']} "
                f"pour {analytics['period']}.")
    rows = evidence.get("observations", [])
    if rows:
        indicator = evidence["indicator"]
        if analytics and analytics.get("operation") == "comparison":
            rows = analytics["items"]
            details = "; ".join(f"{r['entity_label']} : {r['value']} {r['unit']}" for r in rows)
            return f"Comparaison de {indicator['label']} ({_period_label(rows[0])}) : {details}. Écart absolu : {analytics['absolute_difference']} {analytics['unit']}."
        details = "; ".join(f"{row['entity_label']} : {row['value']} {row['unit']} ({_period_label(row)})" for row in rows)
        return f"Observation Gold pour {indicator['label']} : {details}."
    return "Je ne trouve pas de preuve suffisante dans les observations Gold disponibles pour répondre."


def _format_french_grouping(answer: str) -> str:
    preserved_dates: list[str] = []

    def preserve_date(match: re.Match) -> str:
        preserved_dates.append(match.group())
        return f"__ISO_DATE_{len(preserved_dates) - 1}__"

    answer = re.sub(r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b", preserve_date, answer)

    def format_match(match: re.Match) -> str:
        raw = match.group()
        if re.fullmatch(r"(?:19|20)\d{2}", raw):
            return raw
        integer, dot, fraction = raw.partition(".")
        integer = f"{int(integer):,}".replace(",", " ")
        fraction = fraction.rstrip("0") if dot else ""
        return integer + ("," + fraction if fraction else "")
    answer = re.sub(r"(?<!\w)\d+(?:\.\d+)?(?!\w)", format_match, answer)
    for index, date in enumerate(preserved_dates):
        answer = answer.replace(f"__ISO_DATE_{index}__", date)
    return answer


async def answer(message: str, history: list[dict], settings: Settings,
                 simulation: ScenarioRequest | None = None, memory_state: dict | None = None) -> dict:
    resolved_message, memory = resolve_follow_up(message, history, memory_state)
    plan = understand(resolved_message, history)
    if memory:
        plan.references = sorted(memory)
    evidence, sources, warnings, tool = await _resolve_evidence(resolved_message, plan, settings, simulation, history, memory_state)
    evidence["query_plan"] = plan.model_dump()
    evidence["tool"] = tool
    if memory:
        evidence["resolved_references"] = memory
    if plan.intent == "out_of_scope" or tool in {"clarification_required", "gold_query_no_data",
                                                 "official_source_lookup", "metadata_rag_no_match"}:
        generated = _deterministic_answer(plan, evidence)
        provider = "deterministic"
    else:
        conversation = [{"role": item["role"], "content": item["content"][:1000]} for item in history[-8:]]
        payload = json.dumps({"question": message, "resolved_query": resolved_message, "conversation": conversation,
                             "evidence": _generation_evidence(evidence), "sources": sources},
                            ensure_ascii=False, default=str)
        provider = settings.llm_provider
        try:
            generated = await asyncio.wait_for(
                asyncio.to_thread(generate, SYSTEM_PROMPT, payload, settings, 30), timeout=31)
            if not numeric_claims_supported(generated, evidence):
                warnings.append("Une affirmation numérique générée n'est pas étayée par les observations ou calculs; réponse déterministe utilisée.")
                generated = _deterministic_answer(plan, evidence)
                provider = "deterministic_fallback"
        except (LLMUnavailable, asyncio.TimeoutError):
            warnings.append("Le fournisseur LLM est indisponible; réponse déterministe fondée sur les outils.")
            generated = _deterministic_answer(plan, evidence)
            provider = "deterministic_fallback"
    previous_state = memory_state or {}
    next_memory = {"query": previous_state.get("query", resolved_message) if plan.intent == "source_lookup" else resolved_message,
                   "query_plan": plan.model_dump(), "sources": sources or previous_state.get("sources", []),
                   "indicator": evidence.get("indicator"), "period": evidence.get("period_requested") or plan.period,
                   "dimension": evidence.get("dimension"),
                   "entities": [{"code": row.get("entity"), "label": row.get("entity_label")}
                                for row in evidence.get("observations", [])],
                   "values": [{"value": row.get("value"), "unit": row.get("unit"),
                               "period": row.get("starts_on")} for row in evidence.get("observations", [])],
                   "operation": (evidence.get("analytics") or {}).get("operation", plan.operation)}
    if plan.intent != "source_lookup":
        generated = _format_french_grouping(generated)
    return {"answer": generated, "intent": plan.intent, "provider": provider, "model": settings.llm_model,
            "tool": tool, "tool_result": evidence, "sources": sources, "warnings": warnings,
            "memory_state": next_memory}
