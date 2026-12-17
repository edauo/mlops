"""Explain a chart the user is looking at: Gold series -> deterministic stats -> guarded LLM text.

The front only says *which* series are on the chart. Values are re-read from Gold here, the
statistics are computed here, and the LLM only writes prose that the evidence validator checks.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import time
from collections import OrderedDict
from collections.abc import AsyncIterator
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import Annotated, Literal
from urllib.parse import urlparse

import asyncpg
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, model_validator

from app.assistant.evidence_validator import _numeric_values, numeric_claims_supported
from app.assistant.gold_access import ALLOWED_HOSTS
from app.assistant.llm import LLMUnavailable, generate, stream_generate
from app.config import Settings

router = APIRouter(prefix="/api/assistant", tags=["Assistant économique"])
Code = Annotated[str, Field(min_length=1, max_length=256)]
Filter = Annotated[str, Field(max_length=256)]
MAX_POINTS_PER_SERIES = 2000
MAX_POINTS_FOR_LLM = 24
PERCENT_UNITS = {"%", "POURCENTAGE", "POURCENT", "PERCENT"}

SYSTEM_PROMPT = """Tu es l'assistant d'analyse économique de Beyond Numbers. On te donne le graphique que
l'utilisateur regarde et des statistiques déjà calculées, à partir de données officielles (data.gov.ma).
Si "mode" vaut "series", ce sont une à quatre séries dans le temps. Si "mode" vaut "snapshot", c'est
un classement de catégories (régions, secteurs…) à une seule période : parle d'écarts entre catégories,
jamais d'évolution.
Explique en français, simplement, ce que montre ce graphique, en 3 courts paragraphes titrés en gras :
**En bref**, **Ce qui ressort**, **À ne pas conclure**.
Règles strictes :
- Utilise uniquement les nombres présents dans les preuves, recopiés exactement (sans arrondir ni recalculer),
  écrits à la française avec une virgule décimale (9.6 s'écrit 9,6).
- N'invente aucune cause, aucun contexte historique, aucune donnée extérieure.
- Pour un taux en %, une différence s'exprime en points de pourcentage ; une variation relative en %.
- Une corrélation ne prouve pas de lien de cause. Signale les limites fournies (fréquences, unités, lacunes).
- Nomme chaque série par son libellé. 180 mots maximum."""


class ChartSeries(BaseModel):
    """One line of the chart, identified the same way the page filtered Gold observations."""

    domain: Code
    indicator: Code
    label: Annotated[str, Field(min_length=1, max_length=160)]
    # None = not filtered on the page; "" = the page selected "Sans ventilation" (NULL/empty).
    geography: Filter | None = None
    sector: Filter | None = None
    category: Filter | None = None
    frequency: Filter | None = None
    unit: Filter | None = None


class ExplainChartRequest(BaseModel):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    series: Annotated[list[ChartSeries], Field(min_length=1, max_length=30)]
    start: date | None = None
    end: date | None = None
    focus: Literal["auto", "tendance", "comparaison", "rupture"] = "auto"
    # "series": up to 4 lines over time. "snapshot": up to 30 categories at one period (bar ranking).
    mode: Literal["series", "snapshot"] = "series"

    @model_validator(mode="after")
    def validate_series(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("start doit précéder end")
        if self.mode == "series" and len(self.series) > 4:
            raise ValueError("au plus 4 séries dans le temps")
        if self.mode == "snapshot" and not (self.start and self.end):
            raise ValueError("un classement exige la période (start et end)")
        if len({series.label for series in self.series}) != len(self.series):
            raise ValueError("chaque série doit avoir un libellé distinct")
        return self


# --------------------------------------------------------------------------- data access

SERIES_SQL = """SELECT starts_on, ends_on, value, unit, frequency, indicator, source_url, sha256,
       source_locator
  FROM gold.v_observation
 WHERE domain=$1 AND indicator_key=$2
   AND ($3::text IS NULL OR coalesce(geography, '')=$3)
   AND ($4::text IS NULL OR coalesce(sector, '')=$4)
   AND ($5::text IS NULL OR coalesce(category, '')=$5)
   AND ($6::text IS NULL OR coalesce(frequency, '')=$6)
   AND ($7::text IS NULL OR coalesce(unit, '')=$7)
   AND ($8::date IS NULL OR starts_on >= $8)
   AND ($9::date IS NULL OR ends_on <= $9)
 ORDER BY starts_on, ends_on, resource_id, source_row, fact_key
 LIMIT $10"""


async def fetch_series(settings: Settings, body: ExplainChartRequest) -> list[list[dict]]:
    try:
        db = await asyncpg.connect(**settings.database_parameters(), timeout=5, command_timeout=30)
    except (OSError, TimeoutError, asyncpg.PostgresError) as exc:
        raise HTTPException(503, "Entrepôt Gold momentanément indisponible.") from exc
    try:
        result = []
        for series in body.series:
            rows = await db.fetch(SERIES_SQL, series.domain, series.indicator, series.geography,
                                  series.sector, series.category, series.frequency, series.unit,
                                  body.start, body.end, MAX_POINTS_PER_SERIES)
            result.append([dict(row) for row in rows])
        return result
    finally:
        await db.close(timeout=2)


# --------------------------------------------------------------------------- statistics

def _decimal(value) -> Decimal | None:
    if value is None:
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    if not number.is_finite():
        return None
    # Gold stores some values as binary floats (9.6 read back as 9.59999999999999964…). Twelve
    # significant digits drop that noise without touching any published precision.
    with localcontext() as context:
        context.prec = 12
        number = (+number).normalize()
    return number.quantize(Decimal(1)) if number == number.to_integral_value() else number


def _round(value: Decimal | float | None, places: str = "0.01") -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value)).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def _iso(value) -> str:
    return value.isoformat()[:10] if hasattr(value, "isoformat") else str(value)[:10]


def _is_percent(unit: str | None) -> bool:
    return str(unit or "").strip().upper() in PERCENT_UNITS


def _pearson(xs: list[Decimal], ys: list[Decimal]) -> float | None:
    if len(xs) < 4:
        return None
    fx, fy = [float(x) for x in xs], [float(y) for y in ys]
    mx, my = sum(fx) / len(fx), sum(fy) / len(fy)
    sx = math.sqrt(sum((x - mx) ** 2 for x in fx))
    sy = math.sqrt(sum((y - my) ** 2 for y in fy))
    if sx == 0 or sy == 0:
        return None
    return sum((x - mx) * (y - my) for x, y in zip(fx, fy, strict=True)) / (sx * sy)


def clean_series(rows: list[dict]) -> tuple[list[dict], list[str]]:
    """One numeric value per period. Conflicting duplicates make the series unusable."""
    by_period: dict[str, dict] = {}
    warnings = []
    for row in rows:
        value = _decimal(row.get("value"))
        if value is None:
            continue
        period = _iso(row["starts_on"])
        previous = by_period.get(period)
        if previous is not None and previous["value"] != value:
            warnings.append("plusieurs valeurs différentes pour une même période")
            return [], warnings
        by_period[period] = {**row, "starts_on": period, "value": value}
    return [by_period[key] for key in sorted(by_period)], warnings


def series_stats(label: str, points: list[dict]) -> dict:
    unit = points[0].get("unit") if points else None
    if not points:
        return {"label": label, "unit": unit, "points": {"value": 0}}
    first, last = points[0], points[-1]
    low = min(points, key=lambda p: p["value"])
    high = max(points, key=lambda p: p["value"])
    change = last["value"] - first["value"]
    stats = {
        "label": label, "unit": unit, "frequency": first.get("frequency"),
        "points": {"value": len(points)},
        "first": {"period": first["starts_on"], "value": first["value"]},
        "last": {"period": last["starts_on"], "value": last["value"]},
        "minimum": {"period": low["starts_on"], "value": low["value"]},
        "maximum": {"period": high["starts_on"], "value": high["value"]},
        "mean": _round(sum(p["value"] for p in points) / len(points)),
        "change_over_window": {
            "absolute_change": _round(change),
            "absolute_change_unit": "points de pourcentage" if _is_percent(unit) else unit,
            "relative_change_pct": None if first["value"] == 0 else _round(change / abs(first["value"]) * 100),
        },
    }
    if len(points) >= 2:
        previous = points[-2]
        stats["last_step"] = {"from_period": previous["starts_on"], "period": last["starts_on"],
                              "absolute_change": _round(last["value"] - previous["value"])}
    return stats


def _annual(points: list[dict]) -> dict[str, Decimal]:
    years: dict[str, list[Decimal]] = {}
    for point in points:
        years.setdefault(point["starts_on"][:4], []).append(point["value"])
    return {year: sum(values) / len(values) for year, values in years.items()}


def pair_stats(left_label: str, left: list[dict], right_label: str, right: list[dict]) -> dict:
    same_frequency = bool(left and right) and left[0].get("frequency") == right[0].get("frequency")
    same_unit = bool(left and right) and str(left[0].get("unit")) == str(right[0].get("unit"))
    if same_frequency:
        lv = {p["starts_on"]: p["value"] for p in left}
        rv = {p["starts_on"]: p["value"] for p in right}
        alignment = "périodes identiques"
    else:
        lv, rv = _annual(left), _annual(right)
        alignment = "moyennes annuelles (fréquences différentes)"
    common = sorted(set(lv) & set(rv))
    result = {"series": [left_label, right_label], "alignment": alignment,
              "common_points": {"value": len(common)}, "same_unit": same_unit}
    if common:
        result["common_window"] = {"first_period": common[0], "last_period": common[-1]}
    correlation = _pearson([lv[k] for k in common], [rv[k] for k in common])
    result["correlation_levels"] = {"value": _round(correlation)} if correlation is not None else None
    if same_unit and same_frequency and common:
        gap_last = lv[common[-1]] - rv[common[-1]]
        gap_first = lv[common[0]] - rv[common[0]]
        result["gap_first_common"] = {"period": common[0], "absolute_change": _round(gap_first)}
        result["gap_last_common"] = {"period": common[-1], "absolute_change": _round(gap_last)}
    return result


def snapshot_stats(stats: list[dict]) -> dict | None:
    """Ranking of categories at one period: highest, lowest, spread, median, mean."""
    ranked = sorted((item for item in stats if item.get("last")), key=lambda item: item["last"]["value"],
                    reverse=True)
    if not ranked:
        return None
    values = [item["last"]["value"] for item in ranked]
    ordered = sorted(values)
    middle = len(ordered) // 2
    median = ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2
    low, high = ranked[-1], ranked[0]
    return {
        "categories": {"value": len(ranked)},
        "ranking": [{"rank": index + 1, "label": item["label"], "value": item["last"]["value"]}
                    for index, item in enumerate(ranked)],
        "highest": {"label": high["label"], "value": high["last"]["value"]},
        "lowest": {"label": low["label"], "value": low["last"]["value"]},
        "spread_highest_lowest": {"absolute_change": _round(high["last"]["value"] - low["last"]["value"])},
        "ratio_highest_lowest": ({"value": _round(high["last"]["value"] / low["last"]["value"])}
                                 if low["last"]["value"] > 0 else None),
        "median": _round(median),
        "mean": _round(sum(values) / len(values)),
    }


def build_evidence(body: ExplainChartRequest, raw_series: list[list[dict]]) -> tuple[dict, list[str]]:
    warnings: list[str] = []
    cleaned = []
    for spec, rows in zip(body.series, raw_series, strict=True):
        points, issues = clean_series(rows)
        for issue in issues:
            warnings.append(f"« {spec.label} » : {issue}; statistiques non calculées.")
        if not points and not issues:
            warnings.append(f"« {spec.label} » : aucune observation publiée pour ces filtres.")
        cleaned.append(points)
    if body.mode == "snapshot":
        # One value per category: the latest of the requested period.
        cleaned = [points[-1:] for points in cleaned]
    stats = [series_stats(spec.label, points) for spec, points in zip(body.series, cleaned, strict=True)]
    pairs = []
    snapshot = snapshot_stats(stats) if body.mode == "snapshot" else None
    for i in range(len(cleaned) if body.mode == "series" else 0):
        for j in range(i + 1, len(cleaned)):
            if cleaned[i] and cleaned[j]:
                pairs.append(pair_stats(body.series[i].label, cleaned[i], body.series[j].label, cleaned[j]))
    if len({s.get("unit") for s in stats if s.get("unit")}) > 1:
        warnings.append("Les séries n'ont pas la même unité : comparer les tendances, pas les niveaux.")
    if len({s.get("frequency") for s in stats if s.get("frequency")}) > 1:
        warnings.append("Fréquences différentes : la comparaison utilise des moyennes annuelles.")
    for pair in pairs:
        if pair["correlation_levels"] is not None and pair["common_points"]["value"] < 8:
            warnings.append("Corrélation calculée sur peu de points communs : à lire avec prudence.")
            break
    observations = [{"entity_label": spec.label, "starts_on": p["starts_on"], "value": p["value"],
                     "unit": p.get("unit"), "frequency": p.get("frequency")}
                    for spec, points in zip(body.series, cleaned, strict=True) for p in points]
    evidence = {"chart_title": body.title, "focus": body.focus, "mode": body.mode, "series_stats": stats,
                "pairs": pairs, "snapshot": snapshot, "limits": warnings, "observations": observations}
    return evidence, warnings


def _sample(points: list[dict], limit: int = MAX_POINTS_FOR_LLM) -> list[dict]:
    if len(points) <= limit:
        return points
    step = (len(points) - 1) / (limit - 1)
    keep = {round(i * step) for i in range(limit)}
    keep.add(min(range(len(points)), key=lambda i: points[i]["value"]))
    keep.add(max(range(len(points)), key=lambda i: points[i]["value"]))
    return [points[i] for i in sorted(keep)]


def llm_payload(evidence: dict) -> str:
    grouped: dict[str, list[dict]] = {}
    for row in evidence["observations"]:
        grouped.setdefault(row["entity_label"], []).append(row)
    sampled = {label: [{"period": r["starts_on"], "value": r["value"]} for r in _sample(rows)]
               for label, rows in grouped.items()}
    if evidence.get("mode") == "snapshot":
        compact = {key: evidence[key] for key in ("chart_title", "mode", "focus", "snapshot", "limits")}
        compact["period"] = next((row["starts_on"] for row in evidence["observations"]), None)
        compact["unit"] = next((row["unit"] for row in evidence["observations"]), None)
        return json.dumps(compact, ensure_ascii=False, default=str)
    compact = {key: evidence[key] for key in ("chart_title", "mode", "focus", "series_stats", "pairs", "limits")}
    compact["observations_extract"] = sampled
    return json.dumps(compact, ensure_ascii=False, default=str)


# --------------------------------------------------------------------------- prose

def _fr(value) -> str:
    if value is None:
        return "—"
    number = Decimal(str(value)).normalize()
    text = format(number, "f")
    integer, _, fraction = text.partition(".")
    sign = "-" if integer.startswith("-") else ""
    integer = f"{int(integer.lstrip('-') or 0):,}".replace(",", " ")
    return sign + integer + ("," + fraction if fraction else "")


MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
          "octobre", "novembre", "décembre"]


def _when(period: str, frequency: str | None) -> str:
    """Period label without stray numbers (no "2023-01", whose "01" is not an economic value)."""
    if frequency == "annual":
        return period[:4]
    if frequency == "quarterly":
        return f"T{(int(period[5:7]) - 1) // 3 + 1} {period[:4]}"
    return f"{MONTHS[int(period[5:7]) - 1]} {period[:4]}"


SIGN = re.compile(r"(?<![\w])[-+\u2212](?=\d)")
MONTH_PERIOD = re.compile(r"\b((?:19|20)\d{2})-(?:0[1-9]|1[0-2])\b(?!-\d)")
QUARTER = re.compile(r"\bT[1-4]\b")


def _alias(index: int) -> str:
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return f"série [{letters}]"  # brackets: "[A]" is never part of "[AB]"


def chart_claims_supported(text: str, evidence: dict) -> bool:
    """Check every number of `text` against the chart evidence.

    Series labels can contain digits ("15 - 24 ans", "12 mois"): they are swapped for neutral
    aliases in the text and in the evidence before the shared validator runs. Each line is
    checked on its own so that one series' figures are not judged next to another's label.
    Signs are dropped (a fall of 1,9 is reported as -1,9) since the evidence stores magnitudes.
    """
    labels = [stats["label"] for stats in evidence["series_stats"]]
    aliases = {label: _alias(index) for index, label in enumerate(labels)}
    for label in sorted(labels, key=len, reverse=True):
        text = text.replace(label, aliases[label])
    text = MONTH_PERIOD.sub(r"\1", text)
    text = QUARTER.sub("trimestre", text)
    text = SIGN.sub("", text)
    checked = {**evidence,
               "series_stats": [{**stats, "label": aliases[stats["label"]]} for stats in evidence["series_stats"]],
               "pairs": [{**pair, "series": [aliases.get(name, name) for name in pair["series"]]}
                         for pair in evidence["pairs"]],
               "snapshot": _alias_snapshot(evidence.get("snapshot"), aliases),
               "limits": [],
               "observations": [{**row, "entity_label": aliases.get(row["entity_label"], row["entity_label"])}
                                for row in evidence["observations"]]}
    return all(_line_supported(line, _scoped(line, checked)) for line in text.splitlines() if line.strip())


def _line_supported(line: str, evidence: dict) -> bool:
    if numeric_claims_supported(line, evidence):
        return True
    # A computed figure (change, %, mean…) can equal an observed value of another period, and the
    # shared validator would then demand that period's year nearby. Numbers that are computed
    # statistics of the named series are accepted as such; every other observation stays checked.
    computed = [{key: stats.get(key) for key in ("points", "mean", "change_over_window", "last_step")}
                for stats in evidence["series_stats"]]
    computed += [{key: pair.get(key) for key in ("common_points", "correlation_levels",
                                                 "gap_first_common", "gap_last_common")}
                 for pair in evidence["pairs"]]
    if evidence.get("snapshot"):
        computed.append({key: evidence["snapshot"].get(key) for key in (
            "categories", "spread_highest_lowest", "ratio_highest_lowest", "median", "mean")})
    # Observed values (first, last, minimum, maximum) keep their period check: only computed ones count.
    derived = {number for number in _numeric_values(computed) if not (1900 <= number <= 2100)}
    return numeric_claims_supported(line, {
        **evidence, "observations": [row for row in evidence["observations"]
                                     if _decimal(row.get("value")) not in derived]})


def _alias_snapshot(snapshot: dict | None, aliases: dict) -> dict | None:
    if not snapshot:
        return snapshot
    return {**snapshot,
            "ranking": [{**item, "label": aliases.get(item["label"], item["label"])} for item in snapshot["ranking"]],
            "highest": {**snapshot["highest"], "label": aliases.get(snapshot["highest"]["label"])},
            "lowest": {**snapshot["lowest"], "label": aliases.get(snapshot["lowest"]["label"])}}


def _scoped(line: str, evidence: dict) -> dict:
    """Evidence restricted to the series a line names, so a figure is checked against its own series."""
    named = {stats["label"] for stats in evidence["series_stats"] if stats["label"] in line}
    if not named:
        return evidence
    return {**evidence,
            "series_stats": [stats for stats in evidence["series_stats"] if stats["label"] in named],
            "pairs": [pair for pair in evidence["pairs"] if named & set(pair["series"])],
            "observations": [row for row in evidence["observations"] if row["entity_label"] in named],
            "snapshot": _scoped_snapshot(evidence.get("snapshot"), named)}


def _scoped_snapshot(snapshot: dict | None, named: set[str]) -> dict | None:
    """Keep the aggregates, but only the named categories' own values."""
    if not snapshot:
        return snapshot
    return {**snapshot,
            "ranking": [item for item in snapshot["ranking"] if item["label"] in named],
            "highest": snapshot["highest"] if snapshot["highest"]["label"] in named else None,
            "lowest": snapshot["lowest"] if snapshot["lowest"]["label"] in named else None}


def snapshot_explanation(evidence: dict) -> str:
    snapshot = evidence["snapshot"]
    first = next(iter(evidence["observations"]), {})
    unit = first.get("unit") or ""
    period = _when(first.get("starts_on", "")[:10], first.get("frequency")) if first else ""
    # Ordered from highest to lowest; ranks stay implicit so that no unchecked number is printed.
    lines = [f"- **{item['label']}** : {_fr(item['value'])} {unit}" for item in snapshot["ranking"]]
    spread = snapshot["spread_highest_lowest"]["absolute_change"]
    summary = (f"- Écart entre **{snapshot['highest']['label']}** et **{snapshot['lowest']['label']}** : "
               f"{_fr(spread)} {'pts' if _is_percent(unit) else unit}")
    if snapshot.get("ratio_highest_lowest"):
        summary += f", soit un rapport de {_fr(snapshot['ratio_highest_lowest']['value'])}"
    lines.append(summary + ".")
    lines.append(f"- Médiane : {_fr(snapshot['median'])} {unit} ; moyenne simple : {_fr(snapshot['mean'])} {unit}.")
    lines.append("- Un classement à une seule période ne dit rien de l'évolution ni des causes des écarts.")
    lines += [f"- Limite : {limit}" for limit in evidence["limits"]]
    return f"**Classement · {period}**\n\n" + "\n".join(lines)


def deterministic_explanation(evidence: dict) -> str:
    if evidence.get("mode") == "snapshot" and evidence.get("snapshot"):
        return snapshot_explanation(evidence)
    lines = []
    for stats in evidence["series_stats"]:
        if not stats.get("first"):
            lines.append(f"- **{stats['label']}** : aucune donnée exploitable.")
            continue
        change = stats["change_over_window"]
        unit = "pts" if _is_percent(stats["unit"]) else (stats["unit"] or "")
        relative = change["relative_change_pct"]
        lines.append(
            f"- **{stats['label']}** : {_fr(stats['first']['value'])} ({_when(stats['first']['period'], stats.get('frequency'))}) → "
            f"{_fr(stats['last']['value'])} ({_when(stats['last']['period'], stats.get('frequency'))}), soit {_fr(change['absolute_change'])} {unit}"
            + (f" ({_fr(relative)} %)" if relative is not None else "")
            + f". Minimum {_fr(stats['minimum']['value'])} ({_when(stats['minimum']['period'], stats.get('frequency'))}), "
            f"maximum {_fr(stats['maximum']['value'])} ({_when(stats['maximum']['period'], stats.get('frequency'))}).")
    for pair in evidence["pairs"]:
        corr = pair.get("correlation_levels")
        if corr:
            lines.append(f"- Corrélation des niveaux entre « {pair['series'][0]} » et « {pair['series'][1]} » : "
                         f"{_fr(corr['value'])} sur {pair['common_points']['value']} points communs "
                         f"({pair['alignment']}). Une corrélation ne prouve pas de lien de cause.")
    for limit in evidence["limits"]:
        lines.append(f"- Limite : {limit}")
    return "**Résumé chiffré**\n\n" + "\n".join(lines)


def collect_sources(raw_series: list[list[dict]], body: ExplainChartRequest) -> list[dict]:
    found: dict[str, dict] = {}
    for spec, rows in zip(body.series, raw_series, strict=True):
        for row in rows:
            url = row.get("source_url") or ""
            parsed = urlparse(url)
            if parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS and url not in found:
                found[url] = {"label": row.get("indicator") or spec.label, "url": url, "resource_url": url,
                              "version": row.get("sha256"), "sha256": row.get("sha256"),
                              "origin": "postgresql"}
    return list(found.values())


# --------------------------------------------------------------------------- cache

CACHE_TTL_SECONDS = 24 * 3600
CACHE_MAX_ENTRIES = 256
LLM_TIMEOUT_SECONDS = 40
_cache: OrderedDict[str, tuple[float, dict]] = OrderedDict()


def gold_version(raw_series: list[list[dict]]) -> str:
    """Empreinte des valeurs Gold lues : toute republication change la clé du cache."""
    digest = hashlib.sha256()
    for rows in raw_series:
        for row in rows:
            digest.update(f"{_iso(row.get('starts_on'))}|{row.get('value')}|{row.get('sha256') or ''}\n".encode())
        digest.update(b"--\n")
    return digest.hexdigest()[:16]


def cache_key(body: ExplainChartRequest, raw_series: list[list[dict]], settings: Settings) -> str:
    """Clé = hash(graphique, période, angle, version Gold, modèle) : une explication validée est réutilisée."""
    identity = {"chart": body.model_dump(mode="json", exclude={"focus", "start", "end"}),
                "period": [str(body.start), str(body.end)], "focus": body.focus,
                "gold_version": gold_version(raw_series),
                "llm": [settings.llm_provider, settings.llm_model], "prompt": hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()[:8]}
    return hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def cache_get(key: str) -> dict | None:
    entry = _cache.get(key)
    if entry is None:
        return None
    stored_at, value = entry
    if time.monotonic() - stored_at > CACHE_TTL_SECONDS:
        _cache.pop(key, None)
        return None
    _cache.move_to_end(key)
    return value


def cache_put(key: str, value: dict) -> None:
    """Seuls les textes LLM validés sont gardés : un repli déterministe sera retenté plus tard."""
    _cache[key] = (time.monotonic(), value)
    _cache.move_to_end(key)
    while len(_cache) > CACHE_MAX_ENTRIES:
        _cache.popitem(last=False)


HEADINGS = ("en bref", "ce qui ressort", "à ne pas conclure")


def strip_heading_echo(text: str) -> str:
    """Retire une première ligne qui se contente de recopier la liste des rubriques demandées."""
    first, _, rest = text.partition("\n")
    parts = [re.sub(r"[^\w\s]", "", part).strip().lower() for part in first.split(",")]
    if len(parts) >= 2 and all(part in HEADINGS for part in parts):
        return rest.strip()
    return text


def complete_sentences(text: str) -> str:
    """Coupe une réponse tronquée (limite num_predict) après sa dernière phrase complète."""
    text = strip_heading_echo(text.strip())
    if not text or text[-1] in ".!?»*)":
        return text
    cut = max(text.rfind(". "), text.rfind(".\n"), text.rfind("! "), text.rfind("? "))
    return text[:cut + 1].strip() if cut > len(text) // 3 else text


def _jsonable(value):
    return json.loads(json.dumps(value, default=str))


def _payload(evidence: dict, warnings: list[str], text: str, provider: str, settings: Settings,
             sources: list[dict], cached: bool = False) -> dict:
    return {"answer": text, "provider": provider, "model": settings.llm_model,
            "stats": _jsonable(evidence["series_stats"]), "pairs": _jsonable(evidence["pairs"]),
            "snapshot": _jsonable(evidence["snapshot"]), "sources": sources, "warnings": warnings,
            "cached": cached}


async def explain(body: ExplainChartRequest, settings: Settings, raw_series: list[list[dict]]) -> dict:
    evidence, warnings = build_evidence(body, raw_series)
    if not any(stats.get("first") for stats in evidence["series_stats"]):
        return {"answer": "Aucune observation exploitable pour ce graphique.", "provider": "deterministic",
                "model": settings.llm_model, "stats": evidence["series_stats"], "pairs": evidence["pairs"],
                "sources": [], "warnings": warnings}
    sources = collect_sources(raw_series, body)
    key = cache_key(body, raw_series, settings)
    cached = cache_get(key)
    if cached:
        return _payload(evidence, warnings, cached["answer"], cached["provider"], settings, sources, cached=True)
    provider = settings.llm_provider
    validated = False
    try:
        text = await asyncio.wait_for(
            asyncio.to_thread(generate, SYSTEM_PROMPT, llm_payload(evidence), settings, LLM_TIMEOUT_SECONDS),
            timeout=LLM_TIMEOUT_SECONDS + 1)
        text = complete_sentences(text)
        validated = chart_claims_supported(text, evidence)
        if not validated:
            warnings = warnings + ["Un chiffre généré n'était pas dans les données : résumé déterministe affiché."]
            text, provider = deterministic_explanation(evidence), "deterministic_fallback"
    except (LLMUnavailable, asyncio.TimeoutError):
        warnings = warnings + ["LLM indisponible : résumé déterministe affiché."]
        text, provider = deterministic_explanation(evidence), "deterministic_fallback"
    if validated:
        cache_put(key, {"answer": text, "provider": provider})
    return _payload(evidence, warnings, text, provider, settings, sources)


def _event(kind: str, **fields) -> bytes:
    return (json.dumps({"type": kind, **fields}, ensure_ascii=False, default=str) + "\n").encode("utf-8")


async def explain_stream(body: ExplainChartRequest, settings: Settings,
                         raw_series: list[list[dict]]) -> AsyncIterator[bytes]:
    """Flux NDJSON : « evidence » (résumé déterministe immédiat), « delta » (texte LLM), « final ».

    Le texte LLM est validé en entier à la fin, exactement comme sans flux ; s'il cite un chiffre
    absent des données (ou si le flux échoue), « final » porte le résumé déterministe.
    """
    evidence, warnings = build_evidence(body, raw_series)
    if not any(stats.get("first") for stats in evidence["series_stats"]):
        yield _event("final", answer="Aucune observation exploitable pour ce graphique.", provider="deterministic",
                     model=settings.llm_model, validated=False, cached=False, warnings=warnings,
                     stats=_jsonable(evidence["series_stats"]), pairs=[], snapshot=None, sources=[])
        return
    deterministic = deterministic_explanation(evidence)
    sources = collect_sources(raw_series, body)
    key = cache_key(body, raw_series, settings)
    yield _event("evidence", deterministic=deterministic, cache_key=key,
                 **{k: v for k, v in _payload(evidence, warnings, deterministic, "deterministic", settings,
                                              sources).items() if k not in {"answer", "provider", "cached"}})
    cached = cache_get(key)
    if cached:
        yield _event("final", answer=cached["answer"], provider=cached["provider"], model=settings.llm_model,
                     validated=True, cached=True, warnings=warnings)
        return
    parts: list[str] = []
    iterator = stream_generate(SYSTEM_PROMPT, llm_payload(evidence), settings, LLM_TIMEOUT_SECONDS)
    deadline = time.monotonic() + LLM_TIMEOUT_SECONDS + 1
    failure = None
    try:
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise asyncio.TimeoutError
            chunk = await asyncio.wait_for(asyncio.to_thread(next, iterator, None), timeout=remaining)
            if chunk is None:
                break
            parts.append(chunk)
            yield _event("delta", text=chunk)
    except (LLMUnavailable, asyncio.TimeoutError):
        failure = "LLM indisponible : résumé déterministe affiché."
    text = complete_sentences("".join(parts))
    if failure is None and not chart_claims_supported(text, evidence):
        failure = "Un chiffre généré n'était pas dans les données : résumé déterministe affiché."
    if failure:
        yield _event("final", answer=deterministic, provider="deterministic_fallback", model=settings.llm_model,
                     validated=False, cached=False, warnings=warnings + [failure])
        return
    cache_put(key, {"answer": text, "provider": settings.llm_provider})
    yield _event("final", answer=text, provider=settings.llm_provider, model=settings.llm_model,
                 validated=True, cached=False, warnings=warnings)


@router.post("/explain-chart")
async def explain_chart(body: ExplainChartRequest, request: Request):
    settings: Settings = request.app.state.settings
    raw_series = await fetch_series(settings, body)
    try:
        return await explain(body, settings, raw_series)
    except HTTPException:
        raise
    except Exception as error:  # never leak prompts, SQL or secrets
        raise HTTPException(503, f"Explication momentanément indisponible ({type(error).__name__}).") from error


@router.post("/explain-chart/stream")
async def explain_chart_stream(body: ExplainChartRequest, request: Request):
    """Même explication que /explain-chart, mais diffusée au fil de l'eau (NDJSON)."""
    settings: Settings = request.app.state.settings
    raw_series = await fetch_series(settings, body)

    async def events():
        try:
            async for chunk in explain_stream(body, settings, raw_series):
                yield chunk
        except Exception as error:  # never leak prompts, SQL or secrets
            yield _event("error", message=f"Explication momentanément indisponible ({type(error).__name__}).")

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
