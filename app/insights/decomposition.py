"""Tendance de fond (décomposition STL) et détection des points atypiques.

Pour une série mensuelle ou trimestrielle assez longue (au moins deux cycles complets), STL
sépare tendance, saisonnalité et résidu. Une série annuelle n'a pas de saisonnalité : la
tendance est alors une moyenne mobile centrée sur trois ans. Un point est « atypique » quand
son résidu dépasse 3,5 écarts robustes (score z modifié, médiane et MAD), un seuil classique
qui ne se laisse pas influencer par les points atypiques eux-mêmes. La dispersion retenue ne
descend jamais sous la moitié du mouvement typique d'une période à l'autre, pour qu'une série
très lisse ne signale pas chaque petite inflexion. Seules les séries décomposées par STL sont
analysées.
"""

from __future__ import annotations

import math
from decimal import Decimal
from statistics import median

from app.insights.derived import PERIODS_PER_YEAR, _num

ANOMALY_THRESHOLD = 3.5
MAD_SCALE = 0.6745


def _regular(points: list[dict], frequency: str | None) -> bool:
    """Vrai si la série n'a ni trou ni doublon de période (condition de STL)."""
    from app.insights.derived import _date, _months_between

    step = 12 // PERIODS_PER_YEAR.get(frequency or "", 1)
    dates = [_date(p["period"]) for p in points]
    return all(_months_between(a, b) == step for a, b in zip(dates, dates[1:], strict=False))


def _stl(values: list[float], period: int):
    """STL (non robuste : un choc durable reste dans la tendance) ; ``None`` si statsmodels n'est pas installé (repli sur la moyenne mobile)."""
    try:
        import numpy as np
        from statsmodels.tsa.seasonal import STL
    except ImportError:
        return None
    fit = STL(np.asarray(values, dtype=float), period=period, robust=False).fit()
    return fit.trend, fit.seasonal, fit.resid


def decompose(points: list[dict], frequency: str | None) -> dict | None:
    """Tendance, saisonnalité et résidu, point par point. ``None`` si la série est trop courte.

    Renvoie ``method`` (« stl » ou « moyenne mobile ») et une liste ``components`` alignée sur
    ``points`` : période, valeur, tendance, saisonnalité, résidu.
    """
    period = PERIODS_PER_YEAR.get(frequency or "")
    values = [_num(p["value"]) for p in points]
    fit = None
    if period and period > 1 and len(values) >= 2 * period + 1 and _regular(points, frequency):
        fit = _stl(values, period)
    if fit is not None:
        trend, seasonal, resid = fit
        method = "stl"
    elif len(values) >= 3:
        trend = [sum(values[max(0, i - 1):i + 2]) / len(values[max(0, i - 1):i + 2])
                 for i in range(len(values))]
        seasonal = [0.0] * len(values)
        resid = [value - level for value, level in zip(values, trend, strict=True)]
        method = "moyenne mobile"
    else:
        return None
    components = [
        {"period": p["period"], "value": value, "trend": round(float(t), 4),
         "seasonal": round(float(s), 4), "resid": round(float(r), 4)}
        for p, value, t, s, r in zip(points, values, trend, seasonal, resid, strict=True)]
    return {"method": method, "period": period, "components": components}


def _decimals(value) -> int:
    """Nombre de décimales publiées : la valeur attendue n'est pas affichée plus finement."""
    text = format(Decimal(str(value)).normalize(), "f")
    return len(text.split(".")[1]) if "." in text else 0


def robust_scores(residuals: list[float], floor: float = 0.0) -> list[float]:
    """Score z modifié (Iglewicz & Hoaglin), avec un plancher de dispersion.

    ``floor`` évite qu'une série très lisse (dispersion robuste quasi nulle) transforme le
    moindre écart en anomalie. Tous les scores sont nuls si la dispersion reste nulle.
    """
    if not residuals:
        return []
    center = median(residuals)
    sigma = max(median(abs(r - center) for r in residuals) / MAD_SCALE, floor)
    if sigma == 0 or math.isnan(sigma):
        return [0.0] * len(residuals)
    return [(r - center) / sigma for r in residuals]


def noise_floor(values: list[float]) -> float:
    """Moitié du mouvement typique d'une période à l'autre : en dessous, un écart n'est pas atypique."""
    steps = [abs(b - a) for a, b in zip(values, values[1:], strict=False)]
    return 0.5 * median(steps) if steps else 0.0


def anomalies(points: list[dict], frequency: str | None, threshold: float = ANOMALY_THRESHOLD) -> list[dict]:
    """Points dont l'écart à la tendance (saisonnalité retirée) est inhabituel.

    Chaque anomalie donne la période, la valeur publiée, la valeur attendue (tendance +
    saisonnalité), l'écart et son sens. Les séries de moins de huit points ne sont pas analysées :
    trop courtes pour qu'un écart soit qualifié d'atypique.
    """
    if len(points) < 8:
        return []
    result = decompose(points, frequency)
    if result is None or result["method"] != "stl":
        # Sans STL (série annuelle, irrégulière ou trop courte), le dernier point pèse sur sa
        # propre tendance et les saisons passeraient pour des anomalies : on s'abstient.
        return []
    components = result["components"]
    scores = robust_scores([c["resid"] for c in components],
                           noise_floor([c["value"] for c in components]))
    decimals = min(2, max(_decimals(p["value"]) for p in points))
    found = []
    for component, score in zip(components, scores, strict=True):
        if abs(score) >= threshold:
            expected = round(component["trend"] + component["seasonal"], decimals)
            found.append({"period": component["period"], "value": component["value"],
                          "expected": expected, "gap": round(component["value"] - expected, decimals),
                          "side": "au-dessus" if score > 0 else "en dessous", "score": round(score, 2),
                          "method": result["method"]})
    return found


def underlying_trend(points: list[dict], frequency: str | None) -> dict | None:
    """Évolution de la tendance de fond (hors saisonnalité) sur la dernière année disponible."""
    result = decompose(points, frequency)
    if result is None:
        return None
    components = result["components"]
    step = PERIODS_PER_YEAR.get(frequency or "", 1)
    if len(components) <= step:
        return None
    start, end = components[-1 - step], components[-1]
    return {"method": result["method"], "from_period": start["period"], "period": end["period"],
            "from_trend": round(start["trend"], 4), "trend": round(end["trend"], 4),
            "change": round(end["trend"] - start["trend"], 4),
            "seasonal_now": round(end["seasonal"], 4)}
