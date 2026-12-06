"""Read-only adapter for the checked-out, local Gold CSV snapshot.

The adapter exposes a small fixed query surface. It never accepts SQL or writes
to PostgreSQL. Facts are indexed in memory on first use for fast follow-ups.
"""

from __future__ import annotations

import csv
import asyncio
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse


GOLD_DIR = Path(__file__).resolve().parents[2] / "data" / "processed" / "gold" / "build"
ALLOWED_HOSTS = {"data.gov.ma", "www.data.gov.ma"}


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _label(value: str) -> str:
    return re.sub(r"\s*\[[0-9a-f-]{30,}\]\s*$", "", value or "").strip()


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

    def catalog(self) -> list[dict]:
        if self._catalog_cache is not None:
            return self._catalog_cache
        rows = []
        for key, facts in self.by_indicator.items():
            indicator = self.indicators.get(key, {})
            dimensions = set()
            starts = []
            for fact in facts:
                if fact.geography_key:
                    dimensions.add("region")
                if fact.sector_key:
                    dimensions.add("sector")
                period = self.periods.get(fact.period_key, {}).get("starts_on")
                if period:
                    starts.append(period)
            if not dimensions:
                dimensions.add("national")
            for dimension in sorted(dimensions):
                rows.append({"code": key, "label": _label(indicator.get("label", key)),
                             "definition": indicator.get("definition"), "unit": indicator.get("unit"),
                             "domain": indicator.get("domain"), "aggregation": indicator.get("aggregation"),
                             "dimension": dimension, "first_period": min(starts) if starts else None,
                             "last_period": max(starts) if starts else None,
                             "review_status": indicator.get("review_status"),
                             "source_origin": "dvc_official_snapshot"})
        self._catalog_cache = rows
        return rows

    def entities(self, dimension: str) -> list[dict]:
        if dimension in self._entity_cache:
            return self._entity_cache[dimension]
        if dimension == "region":
            source = self.geographies
        elif dimension == "sector":
            source = self.sectors
        else:
            return []
        keys = {fact.geography_key if dimension == "region" else fact.sector_key
                for facts in self.by_indicator.values() for fact in facts
                if (fact.geography_key if dimension == "region" else fact.sector_key)}
        result = sorted(({"code": key, "label": source.get(key, {}).get("label", key)} for key in keys),
                        key=lambda item: item["label"].casefold())
        self._entity_cache[dimension] = result
        return result

    def observations(self, dimension: str, entity_codes: list[str], indicator: str | None = None,
                     period: str | None = None, all_periods: bool = False) -> list[dict]:
        if dimension not in {"region", "sector"} or not entity_codes or len(entity_codes) > 30:
            return []
        keys = [indicator] if indicator else list(self.by_indicator)
        selected: list[tuple[Fact, str, str]] = []
        for key in keys:
            for fact in self.by_indicator.get(key, []):
                entity_key = fact.geography_key if dimension == "region" else fact.sector_key
                other_key = fact.sector_key if dimension == "region" else fact.geography_key
                if entity_key not in entity_codes or other_key:
                    continue
                period_row = self.periods.get(fact.period_key, {})
                starts_on = period_row.get("starts_on", "")
                if period:
                    if "-" in period:
                        start, end = period.split("-", maxsplit=1)
                        if not start <= starts_on[:4] <= end:
                            continue
                    elif starts_on[:4] != period:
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
            entity_label = (self.geographies if dimension == "region" else self.sectors).get(entity_key, {}).get("label", entity_key)
            indicator_meta = self.indicators.get(fact.indicator_key, {})
            result.append({"indicator_code": fact.indicator_key,
                           "indicator_label": _label(indicator_meta.get("label", fact.indicator_key)),
                           "indicator_definition": indicator_meta.get("definition"), "domain": fact.domain,
                           "grain": "year" if self.periods.get(fact.period_key, {}).get("frequency") == "annual" else "period",
                           "starts_on": date.fromisoformat(starts_on), "entity": entity_key,
                           "entity_label": entity_label, "status": "observed", "value": value,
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


async def get_catalog(settings=None) -> list[dict]:
    snapshot = await asyncio.to_thread(get_snapshot)
    return await asyncio.to_thread(snapshot.catalog)


async def get_entities(settings, dimension: str) -> list[dict]:
    snapshot = await asyncio.to_thread(get_snapshot)
    return await asyncio.to_thread(snapshot.entities, dimension)


async def observations(settings, dimension: str, entity_codes: list[str], indicator: str | None = None,
                       period: str | None = None, all_periods: bool = False) -> list[dict]:
    snapshot = await asyncio.to_thread(get_snapshot)
    return await asyncio.to_thread(snapshot.observations, dimension, entity_codes, indicator, period, all_periods)


async def ml_status(settings) -> dict:
    from app.mlops.api import ml_status as get_status
    status = await get_status()
    return status.model_dump()
