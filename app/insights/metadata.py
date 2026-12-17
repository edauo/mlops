"""Métadonnées de lecture d'un indicateur : type (taux, niveau, indice…) et sens favorable.

La couche sémantique (semantic/indicators.yaml) fait foi pour les séries qu'elle décrit ;
pour tous les autres indicateurs Gold, ces métadonnées sont inférées depuis ``measure_type``,
l'unité et le libellé publiés. Une inférence prudente vaut mieux qu'une couleur trompeuse :
sans indice clair, la direction reste ``neutral`` (pas de vert ni de rouge dans l'interface).
"""

from __future__ import annotations

import re
import unicodedata

KINDS = ("rate", "level", "index", "score", "rank")
DIRECTIONS = ("higher_is_better", "higher_is_worse", "neutral")

# Mots-clés évalués sur le libellé normalisé (minuscules, sans accents).
WORSE = ("chomage", "impaye", "creance en souffrance", "deficit", "dette", "inflation",
         "indice des prix", "ipc", "ipp", "sinistr", "deces", "invalidit", "accident")
BETTER = ("produit interieur brut", "pib", "valeur ajoutee", "emploi", "population active occupee",
          "salaries", "affilies", "entreprises declarantes", "masse salariale", "exportation",
          "investissement", "formation brute", "consommation finale", "open budget", "transparence",
          "participation", "supervision")
NEUTRAL_FIRST = ("beneficiaires", "depenses", "credits", "depots", "actif", "passif",
                 "engagements", "creances", "emprunts", "titres", "importation")


def normalise(text: str | None) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text.replace(" ", " ")).strip().lower()


def infer_kind(measure_type: str | None, unit: str | None, label: str | None = None) -> str:
    measure, unit_n, label_n = normalise(measure_type), normalise(unit), normalise(label)
    if measure == "rank" or unit_n.startswith("rang"):
        return "rank"
    if measure == "score" or unit_n.startswith("score"):
        return "score"
    if measure == "rate" or unit_n in {"%", "pourcentage", "pct"} or label_n.startswith("taux"):
        return "rate"
    if unit_n == "indice" or re.search(r"\b(indice|ipc|ipp)\b", label_n):
        return "index"
    return "level"


def infer_direction(label: str | None, kind: str | None = None) -> str:
    """Sens favorable déduit du libellé ; ``neutral`` en cas de doute ou de signal contradictoire."""
    label_n = normalise(label)
    if kind == "rank":
        # Un rang publié se lit « plus petit = mieux classé ».
        return "higher_is_worse"
    worse = any(word in label_n for word in WORSE)
    better = any(word in label_n for word in BETTER)
    if worse == better:
        return "neutral"
    if better and any(label_n.startswith(word) for word in NEUTRAL_FIRST):
        return "neutral"
    return "higher_is_worse" if worse else "higher_is_better"


def indicator_metadata(row: dict, overrides: dict[str, dict] | None = None) -> dict:
    """Type et direction d'un indicateur Gold, avec la provenance de l'information.

    ``row`` reprend les colonnes de ``gold.v_observation`` (indicator_key, indicator, unit,
    measure_type). ``overrides`` associe une clé d'indicateur aux valeurs de la couche sémantique.
    """
    key = row.get("indicator_key")
    if overrides and key in overrides:
        chosen = overrides[key]
        return {"type": chosen["type"], "direction": chosen["direction"], "origin": "semantic"}
    kind = infer_kind(row.get("measure_type"), row.get("unit"), row.get("indicator") or row.get("label"))
    return {"type": kind, "direction": infer_direction(row.get("indicator") or row.get("label"), kind),
            "origin": "inferred"}


def semantic_overrides() -> dict[str, dict]:
    """Type et direction déclarés dans semantic/indicators.yaml, indexés par clé d'indicateur Gold.

    Quand plusieurs séries d'un même indicateur divergent (rare), l'indicateur n'est pas surchargé.
    """
    from app.semantic import catalogue

    found: dict[str, dict] = {}
    conflicts: set[str] = set()
    for spec in catalogue().series.values():
        value = {"type": spec.type, "direction": spec.direction}
        if spec.indicator in found and found[spec.indicator] != value:
            conflicts.add(spec.indicator)
        found.setdefault(spec.indicator, value)
    return {key: value for key, value in found.items() if key not in conflicts}
