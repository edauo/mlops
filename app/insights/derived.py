"""Indicateurs dérivés, calculés de façon déterministe à partir d'une série Gold propre.

Une série est une liste de points ``{"period": "AAAA-MM-JJ", "value": nombre}`` triée par
période, une seule valeur par période (voir ``app.assistant.chart_explainer.clean_series``).

Règle de lecture selon le type d'indicateur :
- ``rate`` (taux en %) et ``score`` (note bornée) : les écarts s'expriment en points ;
- ``level`` (niveau) et ``index`` (indice base 100) : les écarts s'expriment en % relatifs.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

POINT_TYPES = {"rate", "score", "rank"}
PERIODS_PER_YEAR = {"annual": 1, "quarterly": 4, "monthly": 12}
MONTHS_PER_STEP = {"annual": 12, "quarterly": 3, "monthly": 1}


def _num(value) -> float:
    return float(value) if isinstance(value, Decimal) else float(value)


def _date(period: str) -> date:
    return date.fromisoformat(str(period)[:10])


def change_unit(kind: str) -> str:
    """Unité d'un écart pour ce type d'indicateur : « pt » (points) ou « % » (relatif)."""
    return "pt" if kind in POINT_TYPES else "%"


def difference(old, new, kind: str) -> float | None:
    """Écart entre deux valeurs : en points pour un taux/score, en % relatif sinon."""
    old, new = _num(old), _num(new)
    if kind in POINT_TYPES:
        return round(new - old, 2)
    if old == 0:
        return None
    return round((new - old) / abs(old) * 100, 2)


def _months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month)


def change_vs_previous(points: list[dict], kind: str) -> dict | None:
    """Variation de la dernière période par rapport à la précédente publiée."""
    if len(points) < 2:
        return None
    previous, last = points[-2], points[-1]
    value = difference(previous["value"], last["value"], kind)
    if value is None:
        return None
    return {"from_period": previous["period"], "period": last["period"], "value": value,
            "unit": change_unit(kind)}


def year_over_year(points: list[dict], kind: str) -> list[dict]:
    """Glissement annuel : chaque point comparé au point publié exactement un an plus tôt."""
    by_date = {_date(point["period"]): point for point in points}
    result = []
    for point in points:
        current = _date(point["period"])
        try:
            earlier = by_date.get(current.replace(year=current.year - 1))
        except ValueError:  # 29 février
            earlier = None
        if earlier is None:
            continue
        value = difference(earlier["value"], point["value"], kind)
        if value is not None:
            result.append({"period": point["period"], "value": value, "unit": change_unit(kind)})
    return result


def latest_year_over_year(points: list[dict], kind: str) -> dict | None:
    series = year_over_year(points, kind)
    if not series or series[-1]["period"] != points[-1]["period"]:
        return None
    return {**series[-1], "from_period": _date(points[-1]["period"]).replace(
        year=_date(points[-1]["period"]).year - 1).isoformat()}


def moving_average(points: list[dict], window: int = 4, frequency: str = "quarterly") -> list[dict]:
    """Moyenne mobile sur ``window`` périodes consécutives (aucune lacune tolérée dans la fenêtre)."""
    step = MONTHS_PER_STEP.get(frequency)
    result = []
    for end in range(window - 1, len(points)):
        chunk = points[end - window + 1:end + 1]
        if step is not None and any(_months_between(_date(a["period"]), _date(b["period"])) != step
                                    for a, b in zip(chunk, chunk[1:])):
            continue
        result.append({"period": chunk[-1]["period"],
                       "value": round(sum(_num(p["value"]) for p in chunk) / window, 4)})
    return result


def share_of_total(values: dict[str, float], total) -> dict[str, float]:
    """Part de chaque élément dans un total publié (jamais une somme recalculée)."""
    total = _num(total) if total is not None else None
    if not total:
        return {}
    return {label: round(_num(value) / total * 100, 2) for label, value in values.items()}


def trend(points: list[dict], frequency: str | None, kind: str) -> dict | None:
    """Tendance récente : pente des moindres carrés sur deux ans de points (3 au minimum).

    Renvoie la variation ajustée sur la fenêtre et un sens « hausse », « baisse » ou « stable »
    (stable : moins de 0,2 point pour un taux, moins de 1 % pour un niveau ou un indice).
    """
    window = max(3, 2 * PERIODS_PER_YEAR.get(frequency or "", 1))
    recent = points[-window:]
    if len(recent) < 3:
        return None
    xs = list(range(len(recent)))
    ys = [_num(p["value"]) for p in recent]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    denominator = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / denominator
    fitted_change = slope * (len(recent) - 1)
    start = my - slope * mx
    if kind in POINT_TYPES:
        magnitude, threshold = fitted_change, 0.2
    else:
        if start == 0:
            return None
        magnitude, threshold = fitted_change / abs(start) * 100, 1.0
    direction = "stable" if abs(magnitude) < threshold else ("hausse" if magnitude > 0 else "baisse")
    return {"direction": direction, "value": round(magnitude, 2), "unit": change_unit(kind),
            "from_period": recent[0]["period"], "period": recent[-1]["period"], "points": len(recent)}


def extremes(points: list[dict]) -> dict | None:
    if not points:
        return None
    low = min(points, key=lambda p: _num(p["value"]))
    high = max(points, key=lambda p: _num(p["value"]))
    return {"minimum": low, "maximum": high, "first_period": points[0]["period"]}


def last_time_at_or_beyond(points: list[dict]) -> dict | None:
    """Dernière période antérieure où la série était au moins aussi extrême que le dernier point.

    Sert à écrire « le plus bas depuis T2 2015 ». ``None`` si le dernier point n'est extrême
    dans aucun sens par rapport à la période précédente.
    """
    if len(points) < 3:
        return None
    last = _num(points[-1]["value"])
    previous = _num(points[-2]["value"])
    if last == previous:
        return None
    lower = last < previous
    for point in reversed(points[:-1]):
        value = _num(point["value"])
        if (value <= last) if lower else (value >= last):
            return {"side": "bas" if lower else "haut", "period": point["period"], "value": point["value"]}
    return {"side": "bas" if lower else "haut", "period": None, "value": None}
