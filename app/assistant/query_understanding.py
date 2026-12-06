"""Deterministic extraction of the economic query slots used by the assistant."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass, field


def normalize(text: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                            if not unicodedata.combining(c)).split())


@dataclass
class QueryPlan:
    intent: str = "out_of_scope"
    indicator: str | None = None
    period: str | None = None
    region: str | None = None
    sector: str | None = None
    aggregation: str | None = None
    operation: str = "lookup"
    references: list[str] = field(default_factory=list)
    clarification: str | None = None

    def model_dump(self) -> dict:
        return asdict(self)


def parse_period(text: str) -> str | None:
    value = normalize(text)
    span = re.search(r"\b(?:de|entre)\s+((?:19|20)\d{2})\s+(?:a|et|jusqu'a)\s+((?:19|20)\d{2})\b", value)
    if span:
        return f"{span.group(1)}-{span.group(2)}"
    match = re.search(r"\b(?:19|20)\d{2}\b", text)
    if match:
        return match.group()
    normalized = normalize(text)
    if re.search(r"\b(?:cette annee|annee actuelle|aujourd'hui|actuellement)\b", normalized):
        return "CURRENT"
    return None


def detect_intent(text: str, history: list[dict] | None = None) -> str:
    value = normalize(text)
    if re.search(r"\b(simul\w*|rentabil\w*|tresorerie|seuil de rentabilite|investissement|chiffre d'affaires|charges?)\b", value):
        return "finance_simulation"
    if re.search(r"\b(prevision|modele|machine learning|ml|forecast)\b", value):
        return "ml_result"
    if re.search(r"\b(source|sources|d'ou viennent|provenance|lien officiel|url)\b", value):
        return "source_lookup"
    if re.search(r"\b(definition|methodologie|comment interpreter|qu'est.ce que|que signifie)\b", value):
        return "documentary"
    if re.search(r"\b(compar\w*|versus|\bvs\b|entre .+ et |classement|classe|rang|top)\b", value):
        return "comparison"
    if re.search(r"\b(evolution|tendance|historique|augmente|baisse|croissance|variation|depuis|entre \d{4} et \d{4})\b", value):
        return "trend"
    if re.search(r"\b(donnee|indicateur|combien|valeur|nombre|taux|pourcentage|part|ratio|montant|region|secteur|chomage|inflation|pib|salaire|population|entreprise|credit|moyenne|mediane)\w*\b", value):
        return "observation"
    if re.match(r"\s*(et|alors|dans ce cas|qu'en est-il|et en|et pour)\b", value) and history:
        return "follow_up"
    return "out_of_scope"


def understand(text: str, history: list[dict] | None = None) -> QueryPlan:
    intent = detect_intent(text, history)
    value = normalize(text)
    plan = QueryPlan(intent=intent, period=parse_period(text))
    if re.search(r"\b(region|regions|geographique|geographiquement|ville|province)\b", value):
        plan.aggregation = "region"
    elif re.search(r"\b(secteur|secteurs|branche)\b", value):
        plan.aggregation = "sector"
    elif re.search(r"\b(total national|au maroc|national|ensemble du pays)\b", value):
        plan.aggregation = "national"
    if re.search(r"\b(evolution|tendance|historique|augmente|baisse|croissance|variation|depuis)\b", value):
        plan.operation = "trend"
    elif re.search(r"\b(compar\w*|versus|\bvs\b|entre .+ et )\b", value):
        plan.operation = "compare"
    elif re.search(r"\b(classement|classe|rang|top)\b", value):
        plan.operation = "rank"
    elif re.search(r"\b(moyenne|median|ecart.type|minimum|maximum|min\b|max\b)\b", value):
        plan.operation = "descriptive_stats"
    elif re.search(r"\b(rapport|ratio|part de|proportion)\b", value):
        plan.operation = "ratio"
    if intent == "follow_up":
        plan.references.append("previous_query")
    return plan
