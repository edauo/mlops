"""Catalogue des secteurs et vue d'ensemble chiffrée de chaque secteur.

Tout est calculé ici, de façon déterministe, à partir de gold.v_observation :
dernière valeur, variation, glissement annuel, tendance, répartition, classement
et trois enseignements rédigés à partir de ces seuls chiffres (avec leur source).
Un secteur sans données Gold certifiées est « en préparation » et ne renvoie aucun chiffre.
"""

from __future__ import annotations

import hashlib
import time
from decimal import Decimal
from typing import Annotated

import asyncpg
from fastapi import APIRouter, HTTPException, Path, Request

from app.assistant.chart_explainer import SERIES_SQL, _fr, _when, clean_series
from app.config import Settings
from app.insights import decomposition, derived
from app.semantic import Catalogue, CutSpec, SectorSpec, SeriesSpec, catalogue

router = APIRouter(prefix="/api/sectors", tags=["Secteurs"])
SectorId = Annotated[str, Path(min_length=1, max_length=64, pattern=r"^[a-z_]+$")]
CACHE_SECONDS = 600
MAX_SERIES_POINTS = 2000
AVAILABLE, PLANNED = "disponible", "en_preparation"

UNIT_LABELS = {
    "%": "%", "POURCENTAGE": "%", "INDICE": "", "EN MILLIONS DE DHS": "M DH", "EN MILLIONS DHS": "M DH",
    "MILLIONS DE DHS": "M DH", "MDH": "M DH", "MAD": "DH", "PERSONNES": "personnes",
    "ENTREPRISES": "entreprises", "SCORE (0–100)": "/100",
}

_domain_cache: dict = {}
_overview_cache: dict = {}


def unit_label(unit: str | None) -> str:
    return UNIT_LABELS.get(str(unit or "").strip().upper(), str(unit or "").strip())


def _with_unit(text: str, unit: str) -> str:
    if not unit:
        return text
    return f"{text}{unit}" if unit in {"%", "/100"} else f"{text} {unit}"


def format_value(value, kind: str) -> str:
    """Valeur telle que publiée, au format français ; les grands niveaux sans décimales."""
    number = Decimal(str(value))
    if kind in {"level"} and abs(number) >= 1000:
        number = number.quantize(Decimal(1))
    elif kind in {"index", "score"}:
        number = number.quantize(Decimal("0.1"))
    return _fr(number)


def format_change(change: dict | None) -> str | None:
    if not change:
        return None
    value = Decimal(str(change["value"])).quantize(Decimal("0.01") if change["unit"] == "pt" else Decimal("0.1"))
    sign = "+" if value > 0 else ""
    return f"{sign}{_fr(value)} {change['unit']}"


# --------------------------------------------------------------------------- data access

CUT_SQL = {
    "category": """WITH scoped AS (
        SELECT starts_on, value, unit, frequency, indicator, source_url, sha256, category AS label
          FROM gold.v_observation
         WHERE domain=$1 AND indicator_key=$2 AND category IS NOT NULL
           AND ($3::text IS NULL OR category ~ $3) AND NOT (category = ANY($4::text[])))
        SELECT * FROM scoped WHERE starts_on = (SELECT max(starts_on) FROM scoped) ORDER BY label""",
    "geography": """WITH scoped AS (
        SELECT starts_on, value, unit, frequency, indicator, source_url, sha256, geography AS label
          FROM gold.v_observation
         WHERE domain=$1 AND indicator_key=$2 AND geography IS NOT NULL AND sector IS NULL
           AND ($3::text IS NULL OR geography ~ $3) AND NOT (geography = ANY($4::text[])))
        SELECT * FROM scoped WHERE starts_on = (SELECT max(starts_on) FROM scoped) ORDER BY label""",
    "sector": """WITH scoped AS (
        SELECT starts_on, value, unit, frequency, indicator, source_url, sha256, sector AS label
          FROM gold.v_observation
         WHERE domain=$1 AND indicator_key=$2 AND sector IS NOT NULL AND geography IS NULL
           AND ($3::text IS NULL OR sector ~ $3) AND NOT (sector = ANY($4::text[])))
        SELECT * FROM scoped WHERE starts_on = (SELECT max(starts_on) FROM scoped) ORDER BY label""",
    "indicator": """WITH scoped AS (
        SELECT starts_on, value, unit, frequency, indicator, source_url, sha256, indicator AS label
          FROM gold.v_observation
         WHERE domain=$1 AND indicator_key ~ $2 AND geography IS NULL AND sector IS NULL
           AND NOT (indicator = ANY($4::text[])) AND $3::text IS NULL)
        SELECT * FROM scoped WHERE starts_on = (SELECT max(starts_on) FROM scoped) ORDER BY label""",
}


async def _connect(settings: Settings):
    try:
        return await asyncpg.connect(**settings.database_parameters(), timeout=5, command_timeout=30)
    except (OSError, TimeoutError, asyncpg.PostgresError) as exc:
        raise HTTPException(503, "Entrepôt Gold momentanément indisponible.") from exc


async def fetch_domains(settings: Settings) -> set[str]:
    db = await _connect(settings)
    try:
        rows = await db.fetch("""SELECT domain FROM gold.dim_indicator
                                  WHERE review_status = 'CANDIDATE' GROUP BY domain""")
        return {row["domain"] for row in rows}
    finally:
        await db.close(timeout=2)


async def fetch_sector_data(settings: Settings, sector: SectorSpec, cat: Catalogue) -> tuple[dict, dict]:
    """Lit dans Gold les séries des cartes et les coupes (répartition, classement) du secteur."""
    series_ids = list(dict.fromkeys(sector.kpis))
    cut_ids = [cut for cut in (sector.breakdown, sector.ranking) if cut]
    for cut_id in cut_ids:
        national = cat.cuts[cut_id].national
        if national and national not in series_ids:
            series_ids.append(national)
    db = await _connect(settings)
    try:
        series_rows = {}
        for series_id in series_ids:
            spec = cat.series[series_id]
            filters = spec.filters
            rows = await db.fetch(SERIES_SQL, spec.domain, spec.indicator, filters.get("geography"),
                                  filters.get("sector"), filters.get("category"), None, None, None, None,
                                  MAX_SERIES_POINTS)
            series_rows[series_id] = [dict(row) for row in rows]
        cut_rows = {}
        for cut_id in cut_ids:
            cut = cat.cuts[cut_id]
            target = cut.pattern_indicator if cut.dimension == "indicator" else cut.indicator
            rows = await db.fetch(CUT_SQL[cut.dimension], cut.domain, target,
                                  None if cut.dimension == "indicator" else cut.pattern, cut.exclude)
            cut_rows[cut_id] = [dict(row) for row in rows]
        return series_rows, cut_rows
    finally:
        await db.close(timeout=2)


# --------------------------------------------------------------------------- computation

def _points(rows: list[dict]) -> tuple[list[dict], list[str]]:
    cleaned, warnings = clean_series(rows)
    return [{"period": row["starts_on"], "value": row["value"]} for row in cleaned], warnings


def _source(rows: list[dict], label: str) -> dict | None:
    url = next((row.get("source_url") for row in reversed(rows) if row.get("source_url")), None)
    return {"label": label, "url": url} if url else None


def _period(period: str | None, frequency: str | None) -> str:
    return _when(str(period)[:10], frequency) if period else ""


def build_kpi(spec: SeriesSpec, rows: list[dict]) -> dict:
    points, warnings = _points(rows)
    frequency = rows[0].get("frequency") if rows else None
    unit = spec.unit or (unit_label(rows[0].get("unit")) if rows else "")
    kpi = {"id": spec.id, "label": spec.label, "short": spec.short, "type": spec.type,
           "direction": spec.direction, "frequency": frequency, "unit": unit,
           "series": [{"period": p["period"], "value": float(p["value"])} for p in points],
           "source": _source(rows, spec.source), "warnings": warnings,
           "query": {"domain": spec.domain, "indicator": spec.indicator, **spec.filters}}
    if not points:
        kpi.update(latest=None, change=None, yoy=None, trend=None, smoothed=[], underlying=None,
                   anomalies=[])
        return kpi
    last = points[-1]
    kpi.update(
        latest={"period": last["period"], "label": _period(last["period"], frequency),
                "value": float(last["value"]), "display": _with_unit(format_value(last["value"], spec.type), unit)},
        change=derived.change_vs_previous(points, spec.type),
        yoy=derived.latest_year_over_year(points, spec.type) if frequency != "annual" else None,
        trend=derived.trend(points, frequency, spec.type),
    )
    for key in ("change", "yoy"):
        if kpi[key]:
            kpi[key]["display"] = format_change(kpi[key])
            kpi[key]["from_label"] = _period(kpi[key]["from_period"], frequency)
    if kpi["trend"]:
        kpi["trend"]["display"] = format_change(kpi["trend"])
    per_year = derived.PERIODS_PER_YEAR.get(frequency or "", 1)
    kpi["smoothed"] = (derived.moving_average(points, per_year, frequency) if per_year > 1 else [])
    kpi["underlying"] = decomposition.underlying_trend(points, frequency)
    if kpi["underlying"]:
        under = kpi["underlying"]
        under["from_label"] = _period(under["from_period"], frequency)
        under["label"] = _period(under["period"], frequency)
        moved = derived.difference(under["from_trend"], under["trend"], spec.type)
        under["display"] = (format_change({"value": moved, "unit": derived.change_unit(spec.type)})
                            if moved is not None else None)
    kpi["anomalies"] = [
        {**item, "label": _period(item["period"], frequency),
         "display": _with_unit(format_value(item["value"], spec.type), unit),
         "expected_display": _with_unit(format_value(item["expected"], spec.type), unit)}
        for item in decomposition.anomalies(points, frequency)]
    return kpi


def build_cut(cut: CutSpec, rows: list[dict], national: dict | None) -> dict | None:
    """Coupe à une période : une valeur par libellé ; les libellés ambigus sont écartés."""
    values: dict[str, Decimal] = {}
    conflicts = set()
    for row in rows:
        if row.get("value") is None:
            continue
        label = cut.clean_label(str(row["label"]))
        value = Decimal(str(row["value"]))
        if label in values and values[label] != value:
            conflicts.add(label)
        values[label] = value
    for label in conflicts:
        values.pop(label)
    if not values:
        return None
    first = rows[0]
    period = str(first["starts_on"])[:10]
    unit = cut.unit or unit_label(first.get("unit"))
    shares = {}
    if national and national.get("latest") and national["latest"]["period"] == period:
        shares = derived.share_of_total(values, national["latest"]["value"])
    items = sorted(({"label": label, "value": float(value),
                     "display": _with_unit(format_value(value, cut.type), unit),
                     "share_pct": shares.get(label)} for label, value in values.items()),
                   key=lambda item: item["value"], reverse=True)
    for rank, item in enumerate(items, start=1):
        item["rank"] = rank
    return {"id": cut.id, "label": cut.label, "dimension": cut.dimension, "type": cut.type,
            "direction": cut.direction, "period": period, "period_label": _period(period, first.get("frequency")),
            "unit": unit, "items": items, "share_basis": "total national publié" if shares else None,
            "source": _source(rows, cut.source), "excluded_ambiguous": sorted(conflicts)}


def _magnitude(change: dict) -> str:
    return change["display"].lstrip("+-")


def _headline_insights(headline: dict) -> list[dict]:
    latest, change = headline["latest"], headline.get("change")
    source, period = headline["source"], latest["period"]
    text = f"{headline['label']} : {latest['display']} ({latest['label']})."
    if change and change["value"]:
        text += f" {'Hausse' if change['value'] > 0 else 'Baisse'} de {_magnitude(change)} par rapport à {change['from_label']}."
    elif change:
        text += f" Stable par rapport à {change['from_label']}."
    found = [{"figure": latest["display"], "text": text, "source": source, "period": period}]
    yoy = headline.get("yoy")
    points = headline["series"]
    per_year = derived.PERIODS_PER_YEAR.get(headline.get("frequency") or "", 1)
    record = derived.last_time_at_or_beyond(points)
    second = None
    if yoy and headline["type"] == "index":
        second = {"figure": yoy["display"], "text": f"Glissement annuel ({yoy['from_label']} → {latest['label']}) : "
                  f"{yoy['display']}, soit la variation de l'indice sur un an."}
    elif record and len(points) >= 2 * per_year + 2:
        side = "plus bas" if record["side"] == "bas" else "plus haut"
        if record["period"] is None:
            since = _period(points[0]["period"], headline["frequency"])
            second = {"figure": latest["display"], "text": f"C'est le niveau le {side} de la série publiée depuis {since}."}
        else:
            distance = len(points) - 1 - next(i for i, p in enumerate(points) if p["period"] == record["period"])
            if distance > per_year:
                second = {"figure": latest["display"], "text": f"C'est le niveau le {side} depuis "
                          f"{_period(record['period'], headline['frequency'])}."}
    if second is None and yoy:
        window = f"Sur un an ({yoy['from_label']} → {latest['label']})"
        second = {"figure": yoy["display"], "text": f"{window}, le niveau est inchangé." if not yoy["value"]
                  else f"{window}, la variation est de {yoy['display']}."}
    if second is None and headline.get("trend") and headline["trend"]["direction"] != "stable":
        trend = headline["trend"]
        second = {"figure": trend["display"], "text": f"Tendance récente à la {trend['direction']} "
                  f"({trend['display']} sur {trend['points']} périodes, ajustement linéaire)."}
    if second:
        found.append({**second, "source": source, "period": period})
    recent = [item for item in headline.get("anomalies") or []
              if points and len(points) - 1 - next(i for i, p in enumerate(points) if p["period"] == item["period"]) < per_year]
    if recent:
        item = recent[-1]
        found.append({"figure": item["display"], "source": source, "period": item["period"],
                      "text": f"Point atypique en {item['label']} : {item['display']}, {item['side']} des "
                              f"{item['expected_display']} attendus d'après la tendance et la saisonnalité "
                              "(écart inhabituel au regard de l'historique)."})
    return found


def build_insights(kpis: list[dict], breakdown: dict | None, ranking: dict | None) -> list[dict]:
    """Trois enseignements : un chiffre, une phrase, une source. Uniquement des valeurs calculées ici."""
    insights = []
    headline = kpis[0] if kpis else None
    if headline and headline.get("latest"):
        insights += _headline_insights(headline)
    for cut in (ranking, breakdown):
        if cut and len(cut["items"]) >= 2 and len(insights) < 3:
            top, bottom = cut["items"][0], cut["items"][-1]
            text = (f"{cut['label']} ({cut['period_label']}) : {top['label']} arrive en tête ({top['display']}), "
                    f"{bottom['label']} ferme la marche ({bottom['display']}).")
            if top.get("share_pct") is not None:
                share = _fr(Decimal(str(top["share_pct"])).quantize(Decimal("0.1")))
                text += f" {top['label']} représente {share} % du total national."
            insights.append({"figure": top["display"], "text": text, "source": cut["source"],
                             "period": cut["period"]})
    for kpi in kpis[1:]:
        if len(insights) >= 3:
            break
        if kpi.get("latest"):
            text = f"{kpi['label']} : {kpi['latest']['display']} ({kpi['latest']['label']})."
            if kpi.get("change"):
                text += f" Variation par rapport à {kpi['change']['from_label']} : {kpi['change']['display']}."
            insights.append({"figure": kpi["latest"]["display"], "text": text, "source": kpi["source"],
                             "period": kpi["latest"]["period"]})
    return insights[:3]


def gold_version(series_rows: dict, cut_rows: dict) -> str:
    """Empreinte des ressources Gold lues (sha256 des fichiers sources) : change si les données changent."""
    hashes = sorted({row.get("sha256") or "" for rows in (*series_rows.values(), *cut_rows.values()) for row in rows})
    return hashlib.sha256("|".join(hashes).encode()).hexdigest()[:16]


def sector_summary(sector: SectorSpec, available_domains: set[str] | None) -> dict:
    missing_domains = [] if available_domains is None else sorted(set(sector.gold_domains) - available_domains)
    status = PLANNED if sector.planned or missing_domains else AVAILABLE
    return {"id": sector.id, "label": sector.label, "question": sector.question, "status": status,
            "gold_domains": sector.gold_domains, "missing_domains": missing_domains,
            "missing": sector.missing, "caveats": sector.caveats}


def build_overview(sector: SectorSpec, cat: Catalogue, series_rows: dict, cut_rows: dict) -> dict:
    kpis = [build_kpi(cat.series[series_id], series_rows.get(series_id, [])) for series_id in sector.kpis]
    national = {series_id: build_kpi(cat.series[series_id], rows) for series_id, rows in series_rows.items()}
    cuts = {}
    for key in ("breakdown", "ranking"):
        cut_id = getattr(sector, key)
        if cut_id:
            cut = cat.cuts[cut_id]
            cuts[key] = build_cut(cut, cut_rows.get(cut_id, []), national.get(cut.national))
    headline = kpis[0] if kpis else None
    sources = {}
    for item in [*(kpi.get("source") for kpi in kpis), *((cut or {}).get("source") for cut in cuts.values())]:
        if item and item["url"] not in sources:
            sources[item["url"]] = item
    warnings = [f"{kpi['label']} : {warning}" for kpi in kpis for warning in kpi["warnings"]]
    return {
        "sector": sector_summary(sector, None) | {"status": AVAILABLE},
        "as_of": headline["latest"] if headline else None,
        "headline": headline,
        "kpis": kpis,
        "breakdown": cuts.get("breakdown"),
        "ranking": cuts.get("ranking"),
        "insights": build_insights(kpis, cuts.get("breakdown"), cuts.get("ranking")),
        "sources": list(sources.values()),
        "warnings": warnings,
        "gold_version": gold_version(series_rows, cut_rows),
        "method": "Valeurs relues dans gold.v_observation ; variations, glissement annuel, tendance "
                  "(moindres carrés sur deux ans) et parts calculés de façon déterministe.",
    }


# --------------------------------------------------------------------------- routes

async def available_domains(settings: Settings) -> set[str] | None:
    cached = _domain_cache.get("domains")
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    try:
        domains = await fetch_domains(settings)
    except HTTPException:
        return None
    _domain_cache["domains"] = (time.monotonic(), domains)
    return domains


@router.get("", summary="Catalogue des secteurs et disponibilité de leurs données Gold")
async def list_sectors(request: Request):
    settings: Settings = request.app.state.settings
    domains = await available_domains(settings)
    cat = catalogue()
    return {"items": [sector_summary(sector, domains) for sector in cat.sectors],
            "gold_checked": domains is not None}


@router.get("/{sector_id}/overview", summary="Vue d'ensemble chiffrée d'un secteur")
async def sector_overview(sector_id: SectorId, request: Request):
    cat = catalogue()
    sector = cat.sector(sector_id)
    if sector is None:
        raise HTTPException(404, "Secteur inconnu.")
    settings: Settings = request.app.state.settings
    domains = await available_domains(settings)
    summary = sector_summary(sector, domains)
    if summary["status"] != AVAILABLE:
        # Jamais de chiffre non certifié : on décrit seulement le périmètre attendu.
        return {"sector": summary, "as_of": None, "headline": None, "kpis": [], "breakdown": None,
                "ranking": None, "insights": [], "sources": [], "warnings": [], "gold_version": None}
    cached = _overview_cache.get(sector_id)
    if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
        return cached[1]
    series_rows, cut_rows = await fetch_sector_data(settings, sector, cat)
    overview = build_overview(sector, cat, series_rows, cut_rows)
    overview["sector"] = summary
    if not overview["headline"] or not overview["headline"].get("latest"):
        overview["sector"]["status"] = PLANNED
        overview["warnings"].append("Aucune observation publiée pour la série principale.")
    _overview_cache[sector_id] = (time.monotonic(), overview)
    return overview
