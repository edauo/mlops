"""Small deterministic analytics over certified observations."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal


class IncompatibleSeries(ValueError):
    pass


def _compatible(rows: list[dict]) -> None:
    if len({str(row.get("unit")) for row in rows}) > 1:
        raise IncompatibleSeries("Les observations n'ont pas la même unité.")
    if len({row.get("indicator_code") for row in rows}) > 1:
        raise IncompatibleSeries("Les observations ne portent pas sur le même indicateur.")
    if len({row.get("starts_on") for row in rows}) > 1:
        raise IncompatibleSeries("Les observations ne portent pas sur la même période.")


def compare(rows: list[dict]) -> dict:
    _compatible(rows)
    if not rows:
        return {"operation": "comparison", "items": [], "difference": None, "relative_change_pct": None}
    ordered = sorted(rows, key=lambda row: Decimal(row["value"]), reverse=True)
    values = [Decimal(row["value"]) for row in ordered]
    relative = None if values[-1] == 0 else (values[0] - values[-1]) / abs(values[-1]) * 100
    return {"operation": "comparison", "items": ordered,
            "absolute_difference": values[0] - values[-1], "relative_change_pct": relative,
            "unit": rows[0].get("unit"), "period": str(rows[0].get("starts_on"))}


def time_series(rows: list[dict]) -> dict:
    ordered = sorted(rows, key=lambda row: row["starts_on"])
    if not ordered:
        return {"operation": "trend", "items": [], "metrics": None, "reason": "Aucune observation."}
    if len({row.get("unit") for row in ordered}) > 1 or len({row.get("indicator_code") for row in ordered}) > 1:
        raise IncompatibleSeries("La série mélange des indicateurs ou des unités.")
    if all(row.get("grain") == "year" for row in ordered):
        years = [row["starts_on"].year if hasattr(row["starts_on"], "year") else int(str(row["starts_on"])[:4])
                 for row in ordered]
        gaps = sorted(set(range(years[0], years[-1] + 1)) - set(years))
        if gaps:
            return {"operation": "trend", "items": ordered, "metrics": None,
                    "reason": f"La série annuelle a des lacunes ({', '.join(map(str, gaps))}); aucune variation n'est calculée."}
    values = [Decimal(row["value"]) for row in ordered]
    if len(values) < 2:
        return {"operation": "trend", "items": ordered, "metrics": None,
                "reason": "Une seule période est disponible; aucune évolution temporelle ne peut être calculée."}
    delta = values[-1] - values[0]
    pct = None if values[0] == 0 else delta / abs(values[0]) * 100
    return {"operation": "trend", "items": ordered,
            "metrics": {"absolute_change": delta, "relative_change_pct": pct,
                        "first_period": ordered[0]["starts_on"], "last_period": ordered[-1]["starts_on"],
                        "unit": ordered[0].get("unit")}, "reason": None}


def descriptive(rows: list[dict]) -> dict:
    if not rows:
        return {"operation": "descriptive_stats", "count": 0, "mean": None, "median": None, "minimum": None, "maximum": None}
    if len({row.get("unit") for row in rows}) > 1 or len({row.get("indicator_code") for row in rows}) > 1:
        raise IncompatibleSeries("Les statistiques mélangent des indicateurs ou des unités.")
    values = sorted(Decimal(row["value"]) for row in rows)
    middle = len(values) // 2
    median = values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2
    return {"operation": "descriptive_stats", "count": len(values), "mean": sum(values) / len(values),
            "median": median, "minimum": values[0], "maximum": values[-1], "unit": rows[0].get("unit")}


def rank(rows: list[dict], descending: bool = True) -> dict:
    _compatible(rows)
    ordered = sorted(rows, key=lambda row: Decimal(row["value"]), reverse=descending)
    return {"operation": "ranking", "items": [{**row, "rank": index} for index, row in enumerate(ordered, 1)]}


def ratio(numerator: Decimal, denominator: Decimal, unit: str = "") -> Decimal | None:
    if denominator == 0:
        return None
    return numerator / denominator


def compare_ratio(rows: list[dict]) -> dict:
    _compatible(rows)
    if len(rows) != 2:
        raise IncompatibleSeries("Un ratio entre catégories nécessite exactement deux observations comparables.")
    numerator, denominator = (Decimal(row["value"]) for row in rows)
    return {"operation": "ratio", "numerator": rows[0], "denominator": rows[1],
            "value": ratio(numerator, denominator), "unit": "ratio", "period": rows[0].get("starts_on")}
