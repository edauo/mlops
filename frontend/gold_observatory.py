"""Data loading for the Observatoire page from the published Gold API (/api/gold/...).

The functions here are pure: they receive ``fetch(path, params) -> dict`` (the
page's ``api`` helper) and return rows already shaped like the observation rows
the Observatoire charts consume (``entity_label``, ``starts_on``, ``grain``,
``value``, ``unit``, ``status``, ``source_locator``, ``resource_url``...), so the
chart rendering code does not change.

Endpoints used:
- ``GET /api/gold/domains``                               -> list of the Gold domains;
- ``GET /api/gold/indicators?domain=&limit=500&offset=``  -> indicators of one domain;
- ``GET /api/gold/observations?domain=&indicator=&start=&end=&limit=500&offset=``
  -> observations of one indicator for one period;
- ``GET /api/gold/timeseries?domain=&indicator=&geography|sector|category=``
  -> one series over time.
"""

from __future__ import annotations

import json
from datetime import date

PAGE_SIZE = 500
MAX_PERIOD_ROWS = 2000
DIMENSIONS = ("geography", "sector", "category")
DIMENSION_LABELS = {
    "geography": "Territoires",
    "sector": "Secteurs",
    "category": "Catégories",
    "national": "Ensemble (sans ventilation)",
}
GRAINS = {"annual": "year", "quarterly": "quarter", "monthly": "month"}
GRAIN_LABELS = {"year": "Annuelle", "quarter": "Trimestrielle", "month": "Mensuelle"}
LIMITATIONS = [
    "Valeurs publiées au grain source du Gold (statut CANDIDATE uniquement) ; "
    "aucune somme ni agrégation implicite entre catégories.",
    "Plusieurs ressources officielles peuvent couvrir la même période : chaque ligne garde sa source.",
]


def load_domains(fetch) -> list[dict]:
    return list(fetch("gold/domains", None).get("items", []))


def load_indicators(fetch, domain: str) -> list[dict]:
    items: list[dict] = []
    offset = 0
    while True:
        batch = fetch("gold/indicators", {"domain": domain, "limit": PAGE_SIZE, "offset": offset})
        page = batch.get("items", [])
        items.extend(page)
        if len(page) < PAGE_SIZE:
            return items
        offset += PAGE_SIZE


def indicator_label(item: dict) -> str:
    label = str(item.get("indicator") or item["indicator_key"])
    if ":" in label and label.split(":", 1)[0].casefold() == str(item.get("domain", "")).casefold():
        label = label.split(":", 1)[1].replace("_", " ")
    unit = item.get("unit")
    return f"{label} ({unit})" if unit and unit not in label else label


def indicator_definition(item: dict) -> str:
    grain = GRAIN_LABELS.get(GRAINS.get(item.get("frequency"), ""), item.get("frequency") or "—")
    return (f"Indicateur Gold {item['indicator_key']} · unité {item.get('unit') or '—'} · "
            f"fréquence {grain.lower()} · mesure {item.get('measure_type') or '—'} · "
            f"agrégation {item.get('aggregation') or '—'} · {item.get('observations', '—')} observations "
            f"de {str(item.get('first_period') or '')[:10]} à {str(item.get('last_period') or '')[:10]}.")


def _month_starts(first: date, last: date, step: int) -> list[str]:
    year, month = first.year, ((first.month - 1) // step) * step + 1
    out = []
    while (year, month) <= (last.year, last.month):
        out.append(f"{year:04d}-{month:02d}-01")
        month += step
        if month > 12:
            year, month = year + 1, month - 12
    return out


def candidate_periods(item: dict) -> tuple[str, list[str]]:
    """Grain and period starts (most recent first) covered by an indicator."""
    grain = GRAINS.get(item.get("frequency"), item.get("frequency") or "year")
    first = date.fromisoformat(str(item["first_period"])[:10])
    last = date.fromisoformat(str(item["last_period"])[:10])
    if grain == "quarter":
        periods = _month_starts(first, last, 3)
    elif grain == "month":
        periods = _month_starts(first, last, 1)
    else:
        periods = [f"{year:04d}-01-01" for year in range(first.year, last.year + 1)]
    return grain, sorted(periods, reverse=True)


def period_end(start: str, grain: str) -> str:
    begin = date.fromisoformat(start)
    months = {"quarter": 3, "month": 1}.get(grain, 12)
    year, month = begin.year, begin.month + months
    if month > 12:
        year, month = year + 1, month - 12
    return date.fromordinal(date(year, month, 1).toordinal() - 1).isoformat()


def entity_label(value: str | None) -> str:
    if not value:
        return "Ensemble"
    text = str(value)
    if text.startswith("{"):
        try:
            parts = json.loads(text)
        except ValueError:
            return text
        if isinstance(parts, dict):
            return " · ".join(str(v) for k, v in sorted(parts.items()) if k != "geography_level") or text
    return text


def dimension_of(row: dict) -> str:
    return next((name for name in DIMENSIONS if row.get(name)), "national")


def to_observation(row: dict, dimension: str) -> dict:
    """Shape a Gold row like the legacy observation rows used by the charts."""
    code = row.get(dimension) if dimension in DIMENSIONS else None
    starts_on = str(row["starts_on"])[:10]
    dataset_id = row.get("dataset_id") or ""
    return {
        "dimension": dimension, "entity_code": code or "national", "entity_label": entity_label(code),
        "starts_on": starts_on, "grain": GRAINS.get(row.get("frequency"), row.get("frequency")),
        "value": row.get("value"), "unit": row.get("unit") or "", "status": "observed",
        "source_locator": row.get("source_locator") or "", "dataset_version_id": (row.get("sha256") or "")[:12],
        "resource_url": row.get("source_url") or "", "producer": "data.gov.ma",
        "license": "licence indiquée sur la fiche data.gov.ma",
        "quality_status": row.get("review_status") or "CANDIDATE",
        "catalog_url": f"https://data.gov.ma/data/fr/dataset/{dataset_id}" if dataset_id else (row.get("source_url") or ""),
        "retrieved_at": "—", "geography": row.get("geography"), "sector": row.get("sector"),
        "category": row.get("category"), "indicator_key": row.get("indicator_key"),
    }


def load_period(fetch, domain: str, indicator: str, start: str, grain: str,
                max_rows: int = MAX_PERIOD_ROWS) -> tuple[list[dict], bool]:
    """Raw Gold rows of one indicator for one period; True when capped at ``max_rows``."""
    rows: list[dict] = []
    offset = 0
    params = {"domain": domain, "indicator": indicator, "start": start, "end": period_end(start, grain)}
    while len(rows) < max_rows:
        batch = fetch("gold/observations", {**params, "limit": PAGE_SIZE, "offset": offset})
        rows.extend(batch.get("items", []))
        if not batch.get("has_more"):
            return rows, False
        offset += PAGE_SIZE
    return rows[:max_rows], True


def available_dimensions(rows: list[dict]) -> list[str]:
    present = [name for name in DIMENSIONS if any(row.get(name) for row in rows)]
    if any(not any(row.get(name) for name in DIMENSIONS) for row in rows):
        present.append("national")
    return present


def rows_for_dimension(rows: list[dict], dimension: str) -> list[dict]:
    if dimension == "national":
        return [row for row in rows if not any(row.get(name) for name in DIMENSIONS)]
    return [row for row in rows if row.get(dimension)]


def load_series(fetch, domain: str, indicator: str, dimension: str, entity: str,
                filters: dict | None = None) -> dict:
    """Series of one entity, with the metrics the page displays (absolute, relative, CAGR).

    ``filters`` holds the values chosen for the other native dimensions (e.g. a
    product within a region); the API filters on one dimension, the rest is
    matched here.
    """
    wanted = dict(filters or {})
    if dimension in DIMENSIONS:
        wanted[dimension] = entity
    params = {"domain": domain, "indicator": indicator, "limit": PAGE_SIZE}
    # The API accepts one native filter: use the most specific one (category,
    # then sector, then geography) so the 500-row page holds the wanted series.
    server_side = next((name for name in ("category", "sector", "geography") if name in wanted), None)
    if server_side:
        params[server_side] = wanted[server_side]
    raw = fetch("gold/timeseries", params).get("items", [])
    if dimension == "national":
        raw = [row for row in raw if not any(row.get(name) for name in DIMENSIONS)]
    for name, value in wanted.items():
        raw = [row for row in raw if row.get(name) == value]
    items = [to_observation(row, dimension) for row in raw]
    return series_metrics(items, capped=len(raw) >= PAGE_SIZE)


def series_metrics(items: list[dict], capped: bool = False) -> dict:
    result = {"items": items, "metrics": None, "missing_periods": [], "reason": None, "compatible": True}
    if not items:
        result["reason"] = "Aucune observation ne forme une série simple pour cette catégorie."
        return result
    periods = [item["starts_on"] for item in items]
    if len({item["unit"] for item in items}) > 1:
        result["compatible"] = False
        result["reason"] = "Série non tracée : unités différentes selon les sources."
        return result
    if len(set(periods)) != len(periods):
        result["compatible"] = False
        result["reason"] = ("Série non tracée : plusieurs sources ou sous-catégories publient une valeur "
                            "pour la même période.")
        return result
    if capped:
        result["reason"] = f"Seules les {PAGE_SIZE} premières périodes sont affichées."
    if len(items) >= 2:
        first, last = float(items[0]["value"]), float(items[-1]["value"])
        years = int(items[-1]["starts_on"][:4]) - int(items[0]["starts_on"][:4])
        result["metrics"] = {
            "absolute": last - first,
            "relative_pct": (last / first - 1) * 100 if first else None,
            "cagr_pct": ((last / first) ** (1 / years) - 1) * 100 if first > 0 and last > 0 and years > 0 else None,
        }
    return result
