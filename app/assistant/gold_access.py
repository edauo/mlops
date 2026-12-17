"""Read-only access to the published Gold view with a checked-out CSV fallback.

The HCP path reads the same ``gold.v_observation`` contract served by the Gold
API, then falls back to the certified DVC snapshot. Queries are fixed and
parameterized; the LLM never receives SQL access or writes to Gold.
"""

from __future__ import annotations

import asyncio
import calendar
import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import asyncpg


GOLD_DIR = Path(__file__).resolve().parents[2] / "data" / "processed" / "gold" / "build"
ALLOWED_HOSTS = {"data.gov.ma", "www.data.gov.ma"}


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _label(value: str) -> str:
    return re.sub(r"\s*\[[0-9a-f-]{30,}\]\s*$", "", value or "").strip()


def _period_bounds(period: str | None) -> tuple[date | None, date | None]:
    if not period or period == "CURRENT":
        return None, None

    def bounds(value: str) -> tuple[date, date]:
        quarter = re.fullmatch(r"((?:19|20)\d{2})-Q([1-4])", value)
        if quarter:
            year, number = int(quarter.group(1)), int(quarter.group(2))
            month = (number - 1) * 3 + 1
            last_month = month + 2
            return date(year, month, 1), date(year, last_month, calendar.monthrange(year, last_month)[1])
        year_span = re.fullmatch(r"((?:19|20)\d{2})-((?:19|20)\d{2})", value)
        if year_span:
            return date(int(year_span.group(1)), 1, 1), date(int(year_span.group(2)), 12, 31)
        if re.fullmatch(r"(?:19|20)\d{2}", value):
            year = int(value)
            return date(year, 1, 1), date(year, 12, 31)
        raise ValueError("Unsupported Gold period")

    if "/" in period:
        start, end = period.split("/", maxsplit=1)
        return bounds(start)[0], bounds(end)[1]
    return bounds(period)


def _period_matches(period: str | None, starts_on: str) -> bool:
    start, end = _period_bounds(period)
    if start is None or end is None:
        return True
    observed = date.fromisoformat(starts_on[:10])
    return start <= observed <= end


async def _fetch_gold(query: str, settings, *args):
    if settings is None:
        return None
    connection = None
    try:
        connection = await asyncpg.connect(**settings.database_parameters(), timeout=2,
                                           command_timeout=8)
        return await connection.fetch(query, *args, timeout=8)
    except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
        return None
    finally:
        if connection is not None:
            try:
                await connection.close(timeout=1)
            except (asyncpg.PostgresError, OSError, asyncio.TimeoutError):
                pass


@dataclass(frozen=True)
class Fact:
    domain: str
    period_key: str
    indicator_key: str
    source_key: str
    geography_key: str
    sector_key: str
    category_key: str
    value: str
    unit: str
    source_locator: str


class GoldSnapshot:
    def __init__(self, directory: Path):
        self.directory = directory
        self.indicators = {r["indicator_key"]: r for r in _read(directory / "dim_indicator.csv")}
        self.periods = {r["period_key"]: r for r in _read(directory / "dim_period.csv")}
        self.geographies = {r["geography_key"]: r for r in _read(directory / "dim_geography.csv")}
        self.sectors = {r["sector_key"]: r for r in _read(directory / "dim_sector.csv")}
        self.categories = {r["category_key"]: r for r in _read(directory / "dim_category.csv")}
        self.sources = {r["source_key"]: r for r in _read(directory / "dim_source.csv")}
        self.by_indicator: dict[str, list[Fact]] = {}
        self._catalog_cache: list[dict] | None = None
        self._entity_cache: dict[str, list[dict]] = {}
        fact_path = directory / "fact_observation.csv"
        if not fact_path.is_file():
            raise FileNotFoundError(f"Fichier Gold absent: {fact_path}")
        with fact_path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                fact = Fact(row["domain"], row["period_key"], row["indicator_key"], row["source_key"],
                            row.get("geography_key", ""), row.get("sector_key", ""),
                            row.get("category_key", ""), row.get("value", ""), row.get("unit", ""),
                            row.get("source_locator", ""))
                self.by_indicator.setdefault(fact.indicator_key, []).append(fact)

    def catalog(self, domain: str | None = None) -> list[dict]:
        if self._catalog_cache is None:
            rows = []
            for key, facts in self.by_indicator.items():
                indicator = self.indicators.get(key, {})
                if indicator.get("review_status") != "CANDIDATE":
                    continue
                dimensions = set()
                starts = []
                frequencies = set()
                category_dimensions = set()
                for fact in facts:
                    if fact.geography_key:
                        dimensions.add("region")
                    if fact.sector_key:
                        dimensions.add("sector")
                    if fact.category_key:
                        dimensions.add("category")
                    period = self.periods.get(fact.period_key, {}).get("starts_on")
                    period_meta = self.periods.get(fact.period_key, {})
                    if period_meta.get("frequency"):
                        frequencies.add(period_meta["frequency"])
                    category_dimension = self.categories.get(fact.category_key, {}).get("dimension_name")
                    if category_dimension:
                        category_dimensions.add(category_dimension)
                    if period:
                        starts.append(period)
                if not dimensions:
                    dimensions.add("national")
                for dimension in sorted(dimensions):
                    rows.append({"code": key, "label": _label(indicator.get("label", key)),
                                 "definition": indicator.get("definition"), "unit": indicator.get("unit"),
                                 "measure_type": indicator.get("measure_type"),
                                 "periodicity": indicator.get("periodicity"),
                                 "population_scope": indicator.get("population_scope"),
                                 "frequency": next(iter(frequencies)) if len(frequencies) == 1 else None,
                                 "category_dimension": (next(iter(category_dimensions))
                                                        if len(category_dimensions) == 1 else None),
                                 "domain": indicator.get("domain"), "aggregation": indicator.get("aggregation"),
                                 "dimension": dimension, "first_period": min(starts) if starts else None,
                                 "last_period": max(starts) if starts else None,
                                 "review_status": indicator.get("review_status"),
                                 "source_origin": "dvc_official_snapshot"})
            self._catalog_cache = rows
        if domain is None:
            return self._catalog_cache
        return [row for row in self._catalog_cache if row.get("domain") == domain]

    def entities(self, dimension: str, indicator: str | None = None,
                 domain: str | None = None) -> list[dict]:
        if dimension not in {"region", "sector", "category"}:
            return []
        cache_key = f"{dimension}:{indicator or ''}:{domain or ''}"
        if cache_key in self._entity_cache:
            return self._entity_cache[cache_key]
        source = {"region": self.geographies, "sector": self.sectors,
                  "category": self.categories}[dimension]
        field = {"region": "geography_key", "sector": "sector_key",
                 "category": "category_key"}[dimension]
        keys = set()
        for indicator_key, facts in self.by_indicator.items():
            metadata = self.indicators.get(indicator_key, {})
            if indicator and indicator_key != indicator:
                continue
            if domain and metadata.get("domain") != domain:
                continue
            if metadata.get("review_status") != "CANDIDATE":
                continue
            keys.update(getattr(fact, field) for fact in facts if getattr(fact, field))
        result = sorted(({"code": key, "label": source.get(key, {}).get("label", key)} for key in keys),
                        key=lambda item: item["label"].casefold())
        self._entity_cache[cache_key] = result
        return result

    def observations(self, dimension: str, entity_codes: list[str], indicator: str | None = None,
                     period: str | None = None, all_periods: bool = False,
                     domain: str | None = None) -> list[dict]:
        if dimension not in {"region", "sector", "category"} or not entity_codes or len(entity_codes) > 30:
            return []
        field = {"region": "geography_key", "sector": "sector_key",
                 "category": "category_key"}[dimension]
        label_field = {"region": self.geographies, "sector": self.sectors,
                       "category": self.categories}[dimension]
        keys = [indicator] if indicator else list(self.by_indicator)
        selected: list[tuple[Fact, str, str]] = []
        wanted = set(entity_codes)
        for key in keys:
            indicator_meta = self.indicators.get(key, {})
            if indicator_meta.get("review_status") != "CANDIDATE":
                continue
            if domain and indicator_meta.get("domain") != domain:
                continue
            for fact in self.by_indicator.get(key, []):
                entity_key = getattr(fact, field)
                other_fields = {"region": (fact.sector_key, fact.category_key),
                                "sector": (fact.geography_key, fact.category_key),
                                "category": (fact.geography_key, fact.sector_key)}[dimension]
                entity_label = label_field.get(entity_key, {}).get("label", entity_key)
                if not entity_key or entity_key not in wanted and entity_label not in wanted or any(other_fields):
                    continue
                period_row = self.periods.get(fact.period_key, {})
                starts_on = period_row.get("starts_on", "")
                if not _period_matches(period, starts_on):
                    continue
                selected.append((fact, starts_on, entity_key))
        if not selected:
            return []
        if not all_periods and not period:
            latest = max(item[1] for item in selected)
            selected = [item for item in selected if item[1] == latest]
        result = []
        for fact, starts_on, entity_key in selected:
            try:
                value = Decimal(fact.value)
            except InvalidOperation:
                continue
            source = self.sources.get(fact.source_key, {})
            url = source.get("source_url", "")
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                continue
            period_row = self.periods.get(fact.period_key, {})
            frequency = period_row.get("frequency", "")
            indicator_meta = self.indicators.get(fact.indicator_key, {})
            category = self.categories.get(fact.category_key, {})
            result.append({"indicator_code": fact.indicator_key,
                           "indicator_label": _label(indicator_meta.get("label", fact.indicator_key)),
                           "indicator_definition": indicator_meta.get("definition"),
                           "measure_type": indicator_meta.get("measure_type"), "domain": fact.domain,
                           "frequency": frequency,
                           "grain": {"annual": "year", "quarterly": "quarter", "monthly": "month"}.get(frequency, "period"),
                           "starts_on": date.fromisoformat(starts_on), "ends_on": date.fromisoformat(period_row["ends_on"]),
                           "entity": entity_key,
                           "entity_label": label_field.get(entity_key, {}).get("label", entity_key),
                           "category_dimension": category.get("dimension_name"),
                           "status": "observed", "value": value,
                           "unit": fact.unit or indicator_meta.get("unit"),
                           "source_locator": fact.source_locator, "source_resource_id": source.get("resource_id"),
                           "dataset_id": source.get("dataset_id"), "dataset_version_id": source.get("sha256"),
                           "catalog_url": url, "resource_url": url, "sha256": source.get("sha256"),
                           "source_origin": "dvc_official_snapshot",
                           "source": {"label": _label(indicator_meta.get("label", fact.indicator_key)),
                                      "url": url, "resource_url": url, "period": starts_on,
                                      "locator": fact.source_locator, "version": source.get("sha256"),
                                      "sha256": source.get("sha256"), "origin": "dvc_official_snapshot"}})
        return result


@lru_cache(maxsize=1)
def get_snapshot() -> GoldSnapshot:
    return GoldSnapshot(GOLD_DIR)


async def get_catalog(settings=None, domain: str | None = None) -> list[dict]:
    rows = None
    if domain == "HCP_Chomage":
        rows = await _fetch_gold(
            """SELECT v.indicator_key AS code, v.indicator AS label, i.definition, v.unit, v.measure_type,
                  i.periodicity, i.population_scope, v.frequency, v.category_dimension,
                  v.domain, v.aggregation,
                  CASE WHEN v.geography IS NOT NULL THEN 'region'
                       WHEN v.sector IS NOT NULL THEN 'sector'
                       WHEN v.category IS NOT NULL THEN 'category' ELSE 'national' END AS dimension,
                  min(v.starts_on) AS first_period, max(v.starts_on) AS last_period,
                  'postgresql' AS source_origin
           FROM gold.v_observation AS v JOIN gold.dim_indicator AS i USING (indicator_key)
           WHERE ($1::text IS NULL OR v.domain=$1)
           GROUP BY v.indicator_key, v.indicator, i.definition, v.unit, v.measure_type,
                    i.periodicity, i.population_scope, v.frequency, v.category_dimension,
                    v.domain, v.aggregation, dimension
           ORDER BY v.domain, v.indicator, dimension""", settings, domain)
    if rows:
        return [dict(row) for row in rows]
    snapshot = await asyncio.to_thread(get_snapshot)
    return await asyncio.to_thread(snapshot.catalog, domain)


async def get_entities(settings, dimension: str, indicator: str | None = None,
                       domain: str | None = None) -> list[dict]:
    column = {"region": "geography", "sector": "sector", "category": "category"}.get(dimension)
    rows = None
    if column and domain == "HCP_Chomage":
        rows = await _fetch_gold(
            f"""SELECT DISTINCT v.{column} AS code, v.{column} AS label
                FROM gold.v_observation AS v
                WHERE v.{column} IS NOT NULL
                  AND ($1::text IS NULL OR v.indicator_key=$1)
                  AND ($2::text IS NULL OR v.domain=$2)
                ORDER BY label LIMIT 1000""", settings, indicator, domain)
    if rows:
        return [dict(row) for row in rows]
    snapshot = await asyncio.to_thread(get_snapshot)
    return await asyncio.to_thread(snapshot.entities, dimension, indicator, domain)


async def observations(settings, dimension: str, entity_codes: list[str], indicator: str | None = None,
                       period: str | None = None, all_periods: bool = False,
                       domain: str | None = None) -> list[dict]:
    column = {"region": "geography", "sector": "sector", "category": "category"}.get(dimension)
    rows = None
    if column and entity_codes and len(entity_codes) <= 30 and domain == "HCP_Chomage":
        start, end = _period_bounds(period)
        rows = await _fetch_gold(
            f"""SELECT v.*, i.definition FROM gold.v_series_time AS v
                JOIN gold.dim_indicator AS i USING (indicator_key)
                WHERE ($1::text IS NULL OR v.domain=$1)
                  AND ($2::text IS NULL OR v.indicator_key=$2)
                  AND v.{column}=ANY($3::text[])
                  AND ($4::date IS NULL OR v.starts_on >= $4)
                  AND ($5::date IS NULL OR v.ends_on <= $5)
                ORDER BY v.starts_on, v.indicator_key, v.{column}, v.resource_id, v.source_row LIMIT 2000""",
            settings, domain, indicator, entity_codes, start, end)
    if rows:
        latest = max(row["starts_on"] for row in rows) if not all_periods and not period else None
        result = []
        for row in rows:
            if latest is not None and row["starts_on"] != latest:
                continue
            source_url = row.get("source_url", "")
            parsed = urlparse(source_url)
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                continue
            entity_label = row.get({"region": "geography", "sector": "sector", "category": "category"}[dimension])
            frequency = row.get("frequency", "")
            result.append({"indicator_code": row["indicator_key"], "indicator_label": row["indicator"],
                           "indicator_definition": row.get("definition"),
                           "measure_type": row.get("measure_type"), "domain": row["domain"],
                           "frequency": frequency,
                           "grain": {"annual": "year", "quarterly": "quarter", "monthly": "month"}.get(frequency, "period"),
                           "starts_on": row["starts_on"], "ends_on": row["ends_on"],
                           "entity": entity_label, "entity_label": entity_label,
                           "category_dimension": row.get("category_dimension"), "status": "observed",
                           "value": row["value"], "unit": row.get("unit"),
                           "source_locator": row.get("source_locator"), "source_resource_id": str(row.get("resource_id") or ""),
                           "dataset_id": str(row.get("dataset_id") or ""),
                           "dataset_version_id": row.get("sha256"), "catalog_url": source_url,
                           "resource_url": source_url, "sha256": row.get("sha256"),
                           "source_origin": "postgresql",
                           "source": {"label": row["indicator"], "url": source_url,
                                      "resource_url": source_url, "period": str(row["starts_on"]),
                                      "locator": row.get("source_locator"), "version": row.get("sha256"),
                                      "sha256": row.get("sha256"), "origin": "postgresql"}})
        if result:
            return result
    snapshot = await asyncio.to_thread(get_snapshot)
    return await asyncio.to_thread(snapshot.observations, dimension, entity_codes, indicator, period,
                                   all_periods, domain)


async def ml_status(settings) -> dict:
    from app.mlops.api import ml_status as get_status
    status = await get_status()
    return status.model_dump()
