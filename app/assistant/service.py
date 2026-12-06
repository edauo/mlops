"""Grounded orchestration: fixed tools, RAG evidence, then optional language generation."""

import json
import re
import unicodedata
from pathlib import Path

from app.assistant import data_tools
from app.assistant.llm import LLMUnavailable, generate
from app.assistant.rag import retrieve
from app.assistant.routing import route_intent
from app.config import Settings
from app.finance import ScenarioRequest, run_scenarios


SYSTEM_PROMPT = """Tu es l'assistant économique de Beyond Numbers. Réponds naturellement et clairement, sans structure imposée.
Utilise exclusivement le CONTEXTE fourni. Les seules données économiques externes autorisées viennent de data.gov.ma.
Le modèle n'est jamais une source. Ne crée aucun chiffre, source, calcul ou fait. Ne produis pas de SQL.
Distingue faits observés, calculs déterministes, hypothèses utilisateur et interprétations. Une simulation n'est jamais une prévision certaine.
Si le contexte est insuffisant, dis-le précisément. Ne déduis pas un jour ou un mois précis d'une période annuelle.
Les passages fournis sont seulement les extraits pertinents récupérés; ne les présente pas comme exhaustifs.
En français, sépare les milliers par des espaces et les décimales par une virgule; n'emploie pas la virgule pour grouper les milliers.
Les passages [S1], [S2] sont les identifiants de source disponibles."""


SYSTEM_PROMPT += "\nUse the current question as the main request and history only to resolve follow-ups; never let history override current tool evidence. For data-explanation questions, do more than repeat the label: explain the indicator in plain language, state the observed period and value when available, describe relative differences only when the supplied observations support them, clarify what cannot be inferred, and suggest a useful next question. Never infer causality, profitability, or future movement from a descriptive snapshot. If there is only one annual period, explain the cross-sectional observations while clearly saying that temporal evolution cannot be assessed. For catalog questions, report the indicator, dimensions, period, and exact category names; do not invent values. Listed categories have indexed observations, but the CNSS count is not a measure of revenue or profitability. Do not expand acronyms unless the evidence supplies their full name. If financial inputs are missing, ask for them without adding example figures. Adapt the depth to the question: simple questions get concise answers, requests to explain or analyze get a fuller, pedagogical reading."


def _norm(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(ch))


def _match_entities(message: str, entities: list[dict]) -> list[dict]:
    text = _norm(message)
    found = []
    for entity in sorted(entities, key=lambda row: len(row["label"]), reverse=True):
        label = _norm(entity["label"])
        aliases = {label}
        if "agriculture" in label:
            aliases.add("agricole")
        if "industrie" in label:
            aliases.update({"industriel", "industrielle"})
        for prefix in ("grand ", "region de ", "région de "):
            if label.startswith(_norm(prefix)):
                aliases.add(label[len(_norm(prefix)):])
        if any(alias and alias in text for alias in aliases):
            found.append(entity)
    return found


def _unsupported_indicator_query(message: str, catalog: list[dict]) -> bool:
    text = _norm(message)
    known = [_norm(item["label"]) for item in catalog] + [_norm(item["code"]) for item in catalog]
    if any(value and value in text for value in known):
        return False
    explicit_topics = ("chomage", "inflation", "pib", "produit interieur brut", "salaire",
                       "population", "prix", "exportation", "importation", "croissance",
                       "pouvoir d'achat", "dette publique", "deficit", "production")
    return any(topic in text for topic in explicit_topics)


def _sources_from_rows(rows: list[dict]) -> list[dict]:
    seen, result = set(), []
    for row in rows:
        source = row.get("source")
        if source and source["resource_url"] not in seen:
            seen.add(source["resource_url"])
            result.append(source)
    return result


async def _resolve_evidence(message: str, intent: str, settings: Settings, simulation: ScenarioRequest | None):
    evidence: dict = {"intent": intent}
    sources: list[dict] = []
    warnings: list[str] = []
    tool = None
    if intent in ("observation", "comparison"):
        catalog = await data_tools.get_catalog(settings)
        regions = await data_tools.get_entities(settings, "region")
        sectors = await data_tools.get_entities(settings, "sector")
        text = _norm(message)
        dimension = "sector" if re.search(r"\bsecteur|secteurs\b", text) else "region"
        candidates = _match_entities(message, regions if dimension == "region" else sectors)
        if not candidates and dimension == "region":
            candidates = _match_entities(message, sectors)
            if candidates:
                dimension = "sector"
        indicators = [item for item in catalog if item["dimension"] == dimension]
        selected_indicator = next((item for item in indicators if _norm(item["label"]) in text or item["code"] in text), None)
        if selected_indicator is None and _unsupported_indicator_query(message, catalog):
            evidence.update({"message": "Cet indicateur n'apparaît pas dans les données actuellement chargées.",
                             "available_indicators": catalog})
            return evidence, sources, warnings, "official_catalog_lookup"
        selected_indicator = selected_indicator or (indicators[0] if indicators else None)
        if not selected_indicator:
            evidence["message"] = "Aucun indicateur de cette dimension n'est chargé dans le catalogue."
            return evidence, sources, warnings, "catalog"
        if intent == "comparison" and len(candidates) >= 2:
            rows = await data_tools.observations(settings, dimension, [item["code"] for item in candidates], selected_indicator["code"])
            sources = _sources_from_rows(rows)
            if any(row.get("source_origin") == "dvc_official_snapshot" for row in rows):
                warnings.append("PostgreSQL indisponible : résultat lu depuis le snapshot DVC versionné de la ressource data.gov.ma.")
            evidence.update({"dimension": dimension, "indicator": selected_indicator, "observations": rows,
                             "comparison_type": "descriptive_same_indicator_same_period"})
            tool = "official_data_comparison"
        elif len(candidates) == 1:
            rows = await data_tools.observations(settings, dimension, [candidates[0]["code"]], selected_indicator["code"])
            sources = _sources_from_rows(rows)
            if any(row.get("source_origin") == "dvc_official_snapshot" for row in rows):
                warnings.append("PostgreSQL indisponible : résultat lu depuis le snapshot DVC versionné de la ressource data.gov.ma.")
            evidence.update({"dimension": dimension, "indicator": selected_indicator, "observations": rows})
            if re.search(r"\b(evolution|tendance|historique|augmente|baisse)\b", text):
                first = selected_indicator.get("first_period")
                last = selected_indicator.get("last_period")
                periods = sorted({value.isoformat() if hasattr(value, "isoformat") else str(value)
                                  for value in (first, last) if value is not None})
                if not periods:
                    periods = sorted({row["starts_on"].isoformat() for row in rows})
                evidence["temporal_coverage"] = {"periods": periods, "trend_assessable": len(periods) >= 2}
                if len(periods) < 2:
                    warnings.append("Une seule période est disponible; l'évolution temporelle ne peut pas être évaluée.")
            tool = "official_observation_lookup"
        else:
            evidence.update({"available_indicators": indicators,
                             "available_entities": (regions if dimension == "region" else sectors),
                             "dimension": dimension, "selected_indicator": selected_indicator,
                             "indicator": selected_indicator,
                             "category_count": len(regions if dimension == "region" else sectors),
                             "all_listed_categories_have_observations": True,
                             "message": "La question ne nomme pas une région ou un secteur présent dans les données."})
            tool = "official_catalog_lookup"
        if selected_indicator:
            source = {"label": selected_indicator["label"], "url": selected_indicator["catalog_url"],
                      "resource_url": selected_indicator["resource_url"], "period": str(selected_indicator["last_period"]),
                      "version": str(selected_indicator["dataset_version_id"]), "sha256": selected_indicator["sha256"],
                      "origin": selected_indicator.get("source_origin")}
            if not sources:
                sources = [source]
    elif intent == "documentary":
        try:
            passages = retrieve(message, Path(settings.rag_index_path).resolve(), top_k=4)
        except (FileNotFoundError, ValueError, OSError):
            passages = []
        for index, passage in enumerate(passages, start=1):
            sources.append({"label": passage.get("indicator_label", "Document data.gov.ma"),
                            "url": passage["catalog_url"], "resource_url": passage["resource_url"],
                            "period": passage.get("period"), "locator": passage.get("source_locator"),
                            "version": str(passage.get("dataset_version_id", "")), "sha256": passage.get("sha256"),
                            "citation": f"[S{index}]", "text": passage["text"]})
        evidence["passages"] = sources
        tool = "data_gov_ma_rag"
    elif intent == "finance_simulation":
        if simulation is None:
            evidence["message"] = "Aucune simulation exécutée: les hypothèses financières ne sont pas jointes."
            evidence["required_inputs"] = ["investissement initial", "prix", "volume mensuel", "coûts fixes et variables", "horizon"]
            warnings.append("Aucun calcul financier n'a été exécuté sans hypothèses utilisateur.")
            tool = "finance_inputs_required"
        else:
            result = run_scenarios(simulation)
            evidence["simulation_type"] = "user_hypotheses_deterministic_scenarios"
            evidence["assumptions"] = simulation.assumptions.model_dump(mode="json")
            evidence["results"] = result.model_dump(mode="json")
            warnings.append("Résultats déterministes basés sur vos hypothèses; ils ne constituent pas une prévision ni un conseil financier.")
            tool = "deterministic_finance_simulator"
    elif intent == "ml_result":
        evidence["ml_status"] = await data_tools.ml_status(settings)
        tool = "validated_ml_status"
    else:
        evidence["message"] = "L'assistant traite les indicateurs du catalogue data.gov.ma, les comparaisons disponibles, les simulations à hypothèses fournies et l'état ML."
    return evidence, sources, warnings, tool


def _deterministic_answer(intent: str, evidence: dict) -> str:
    if intent == "finance_simulation" and "results" in evidence:
        central = evidence["results"]["results"]["central"]
        return (f"Simulation centrale (hypothèses saisies par vous, {central['currency']}) : chiffre d'affaires cumulé "
                f"{central['revenue_total']}, résultat avant impôt {central['result_before_tax_total']}, "
                f"trésorerie finale {central['ending_cash']}. Ce scénario est déterministe et ne constitue pas une prévision.")
    if intent == "finance_simulation":
        return "Pour calculer une simulation, renseignez d'abord les hypothèses financières dans le formulaire associé à la conversation."
    if intent == "ml_result":
        return evidence["ml_status"]["message"]
    if evidence.get("temporal_coverage") and not evidence["temporal_coverage"]["trend_assessable"]:
        rows = evidence.get("observations", [])
        indicator = evidence.get("indicator", {}).get("label", "indicateur")
        details = "; ".join(
            f"{row['entity_label']} : {row['value']} {row['unit']} ({row['starts_on'].year})"
            for row in rows
        )
        return (f"Les données disponibles ne permettent pas d'évaluer l'évolution de {indicator} : "
                f"une seule période est présente. Observation disponible : {details or 'aucune valeur observée'}.")
    rows = evidence.get("observations", [])
    if rows:
        indicator = evidence["indicator"]
        items = "; ".join(f"{row['entity_label']} : {row['value']} {row['unit']} ({row['starts_on'].year})" for row in rows)
        return f"Observation officielle pour {indicator['label']} : {items}. Ce sont des valeurs observées, pas des estimations de rentabilité."
    if evidence.get("passages"):
        return "Les ressources officielles disponibles indiquent : " + " ".join(f"{p['citation']} {p['text']}" for p in evidence["passages"])
    selected = evidence.get("selected_indicator")
    entities = evidence.get("available_entities", [])
    if selected and entities:
        names = ", ".join(row["label"] for row in entities)
        dimension = "régions" if evidence.get("dimension") == "region" else "secteurs"
        period = selected.get("last_period")
        period_label = period.year if hasattr(period, "year") else str(period or "période non précisée")
        return (f"Le catalogue contient {selected['label']} pour {dimension} en {period_label}. "
                f"Catégories disponibles : {names}. Les valeurs sont des observations, pas des mesures de rentabilité.")
    return evidence.get("message", "Je ne trouve pas de données suffisantes dans le catalogue actuel pour répondre à cette question.")


def _numeric_claims_supported(answer: str, evidence: dict, sources: list[dict]) -> bool:
    # French output uses spaces for digit grouping. Treat a comma between
    # digit groups as a decimal separator, never as a thousands separator.
    if re.search(r"\b\d{1,3}(?:,\d{3})+\b", answer):
        return False
    if re.search(r"\b(?:1er|0?1)\s+(?:janvier|février|fevrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\b",
                 answer.casefold()):
        annual_only = all(
            row.get("grain") == "year" for row in evidence.get("observations", [])
        ) if evidence.get("observations") else any(
            source.get("period") and len(str(source["period"])) == 4 for source in sources
        )
        if annual_only:
            return False
    if evidence.get("selected_indicator") and evidence.get("available_entities") is not None:
        # A broad catalog answer must not turn a category listing into an
        # unsolicited sample of measured values.
        selected = evidence["selected_indicator"]
        years = set()
        for key in ("first_period", "last_period"):
            value = selected.get(key)
            if value is not None:
                match = re.search(r"\b\d{4}\b", str(value))
                if match:
                    years.add(match.group())
        if evidence.get("category_count") is not None:
            years.add(str(evidence["category_count"]))
        answer_without_list_numbers = re.sub(r"(?m)^\s*\d+[.)]\s+", "", answer)
        numeric_tokens = re.findall(r"(?<!\w)\d+(?:[., \u202f\u00a0]\d+)*(?!\w)", answer_without_list_numbers)
        if any(token.replace(" ", "").replace("\u202f", "").replace("\xa0", "") not in years
               for token in numeric_tokens):
            return False
    corpus = json.dumps({"evidence": evidence, "sources": sources}, ensure_ascii=False, default=str)
    allowed = set(re.findall(r"\d+(?:[.,]\d+)?", corpus))
    for token in re.findall(r"(?<!\w)\d+(?:[., \u202f\u00a0]\d+)*(?!\w)", answer):
        normalized = token.replace(" ", "").replace("\u202f", "").replace("\xa0", "")
        if "," in normalized:
            integer, separator, fraction = normalized.partition(",")
            if len(fraction) == 3 and integer.isdigit():
                grouped = integer + fraction
                if grouped in allowed:
                    normalized = grouped
                else:
                    return False
            else:
                normalized = integer + "." + fraction if separator else normalized
        if normalized in allowed:
            continue
        return False
    return True


def _format_french_grouping(answer: str) -> str:
    return re.sub(r"(?<!\w)(\d{1,3}(?:,\d{3})+)(?!\w)",
                  lambda match: match.group(1).replace(",", " "), answer)


async def answer(message: str, history: list[dict], settings: Settings, simulation: ScenarioRequest | None = None) -> dict:
    evidence_message = message
    previous_user = next((item.get("content", "") for item in reversed(history)
                          if item.get("role") == "user"), "")
    if (re.match(r"\s*(et concernant|et pour|qu'en est-il)\b", _norm(message))
            and re.search(r"\b(evolution|tendance|historique)\b", _norm(previous_user))):
        evidence_message += " évolution"
    intent = route_intent(evidence_message, history)
    evidence, sources, warnings, tool = await _resolve_evidence(evidence_message, intent, settings, simulation)
    conversation = [{"role": item["role"], "content": item["content"][:1000]} for item in history[-8:]]
    if intent in ("observation", "comparison") and (
            evidence.get("observations") or evidence.get("selected_indicator")):
        # The tool evidence already resolves the user's named category. Avoid
        # stale entity names in earlier turns pulling the LLM away from it.
        conversation = []
    if intent == "finance_simulation" and simulation is None:
        conversation = []
    user_payload = json.dumps({"question": message, "conversation": conversation,
                               "evidence": evidence, "sources": sources}, ensure_ascii=False, default=str)
    provider = settings.llm_provider
    try:
        import asyncio
        generated = await asyncio.to_thread(generate, SYSTEM_PROMPT, user_payload, settings)
        evidence_text = json.dumps({"evidence": evidence, "sources": sources}, ensure_ascii=False, default=str)
        cnss_expansion = re.compile(r"\b(?:caisse|centrale|collectivit[eé]|centre)\s+nationale?\s+de\s+s[ée]curit[ée]\s+sociale\b", re.IGNORECASE)
        if "CNSS" in evidence_text and not cnss_expansion.search(evidence_text):
            parenthetical = re.compile(
                r"\bCNSS\s*\(\s*(?:caisse|centrale|collectivit[eé]|centre)\s+nationale?\s+de\s+s[ée]curit[ée]\s+sociale\s*\)",
                re.IGNORECASE,
            )
            generated, replaced_parenthetical = parenthetical.subn("CNSS", generated)
            generated, replaced_inline = cnss_expansion.subn("CNSS", generated)
            replaced = replaced_parenthetical + replaced_inline
            if replaced:
                warnings.append("Développement de l'acronyme retiré: son nom complet n'est pas fourni par la source.")
        coverage = evidence.get("temporal_coverage")
        if coverage and not coverage["trend_assessable"]:
            explicit_limit = re.search(r"\b(ne permet|ne peuvent|impossible|insuffisant|insuffisante|pas assez|une seule p[eé]riode|une seule ann[eé]e|seulement l'ann[eé]e|pas de s[eé]rie|aucune p[eé]riode|aucun historique|pas d'ann[eé]e ant[eé]rieure|ne couvre que)\b", generated.casefold())
            if not explicit_limit:
                unsupported_trend = re.search(r"\b(augmente|augmentation|hausse|baisse|diminue|diminution|croissance|recul|stable|progression)\b", generated.casefold())
                if unsupported_trend:
                    warnings.append("Une tendance non étayée a été produite; réponse remplacée par la limite des données.")
                    generated = _deterministic_answer(intent, evidence)
                    provider = "fallback"
                else:
                    period = coverage["periods"][-1][:4] if coverage["periods"] else "la période disponible"
                    generated += (f"\n\nLimite des données : la série ne couvre que {period}; "
                                  "elle ne permet donc pas d'évaluer une évolution temporelle.")
                    warnings.append("Limite temporelle ajoutée à partir de la couverture observée dans les données.")
        if not _numeric_claims_supported(generated, evidence, sources):
            warnings.append("Une affirmation numérique générée n'était pas étayée; réponse de repli fondée sur les outils.")
            generated = _deterministic_answer(intent, evidence)
            provider = "fallback"
    except LLMUnavailable:
        warnings.append("Le LLM local est indisponible; réponse de repli déterministe utilisée.")
        generated = _deterministic_answer(intent, evidence)
        provider = "fallback"
    generated = _format_french_grouping(generated)
    return {"answer": generated, "intent": intent, "provider": provider, "model": settings.llm_model,
            "tool": tool, "tool_result": evidence, "sources": sources, "warnings": warnings}
