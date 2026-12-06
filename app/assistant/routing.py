"""Conservative, deterministic intent routing."""

import re
import unicodedata


def _normalize(value: str) -> str:
    return "".join(char for char in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(char))


def route_intent(message: str, history: list[dict] | None = None) -> str:
    text = _normalize(message)
    finance = re.search(r"\b(simul\w*|rentabil\w*|tresorerie|seuil de rentabilit\w*|investissement|chiffre d'affaires|charges?)\b", text)
    ml = re.search(r"\b(prevision|modele|machine learning|ml|forecast)\b", text)
    comparison = re.search(r"\b(compar\w*|versus|vs|meilleur\w*|entre .+ et |plus interessant)\b", text)
    if comparison and re.search(r"\b(recette|cuisine|plat|restaurant)\b", text):
        comparison = None
    data = re.search(r"\b(donne\w*|indicateur\w*|effectif\w*|cnss|region\w*|secteur\w*|valeur\w*|combien|evolution|tendance|annee|agricol\w*|industri\w*)\b", text)
    document = re.search(r"\b(definition|explique\w*|source|methodologie|qu'est.ce que|comment interpreter)\b", text)
    if finance:
        return "finance_simulation"
    if ml:
        return "ml_result"
    if comparison:
        return "comparison"
    # Explicit requests for definitions or methodology take precedence over
    # incidental indicator vocabulary in the same sentence.
    if document:
        return "documentary"
    # Current economic topics take precedence over the word "explique";
    # this allows the data tool to verify whether a trend can be assessed.
    if data:
        return "observation"
    # History helps only with genuinely elliptical follow-ups. It must not
    # let words from an earlier request override the current question.
    if re.match(r"\s*(et|alors|dans ce cas|qu'en est-il)\b", text):
        previous_user = next((item.get("content", "") for item in reversed(history or [])
                              if item.get("role") == "user"), "")
        if previous_user:
            return route_intent(previous_user)
    return "out_of_scope"
