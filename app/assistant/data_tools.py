"""Fixed, parameterized read-only economic tools; no LLM-generated SQL."""

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

import asyncpg
from fastapi import HTTPException

from app.config import Settings
from app.observatory import facts, side

SNAPSHOT = Path(__file__).resolve().parents[2] / "data" / "mlops" / "observations.csv"
ALLOWED_HOSTS = {"data.gov.ma", "www.data.gov.ma"}


def _source(row: dict) -> dict:
    return {"label": row.get("indicator_label", row.get("indicator_code", "Source officielle")),
            "url": row["catalog_url"], "resource_url": row["resource_url"],
            "period": str(row.get("starts_on", "")), "locator": row.get("source_locator"),
            "version": str(row.get("dataset_version_id", "")), "sha256": row.get("sha256")}


async def _connect(settings: Settings):
    try:
        return await asyncpg.connect(**settings.database_parameters(), timeout=3, command_timeout=8)
    except (OSError, asyncpg.PostgresError) as error:
        raise HTTPException(503, "Les données économiques sont momentanément indisponibles.") from error


async def get_catalog(settings: Settings) -> list[dict]:
    try:
        db = await _connect(settings)
        try:
            rows = await db.fetch("""
          SELECT i.code, i.label, i.definition, i.unit, f.grain,
                 CASE WHEN f.region_code IS NOT NULL THEN 'region' ELSE 'sector' END AS dimension,
                 min(f.starts_on) AS first_period, max(f.starts_on) AS last_period,
                 f.catalog_url, f.resource_url, f.dataset_version_id, f.sha256
          FROM fact_economic_indicator f JOIN indicator i ON i.code=f.indicator_code
          WHERE (f.region_code IS NOT NULL AND f.sector_code IS NULL)
             OR (f.region_code IS NULL AND f.sector_code IS NOT NULL)
          GROUP BY i.code, i.label, i.definition, i.unit, f.grain, dimension, f.catalog_url,
                   f.resource_url, f.dataset_version_id, f.sha256
          ORDER BY i.code, dimension
            """)
            return [dict(row) for row in rows]
        finally:
            await db.close()
    except HTTPException:
        return _snapshot_catalog()


async def get_entities(settings: Settings, dimension: str) -> list[dict]:
    if dimension not in ("region", "sector"):
        raise ValueError("dimension must be region or sector")
    axis, other = side(dimension)
    try:
        db = await _connect(settings)
        try:
            return [dict(row) for row in await db.fetch(f"""
          SELECT DISTINCT {axis}_code AS code, {axis}_label AS label
          FROM fact_economic_indicator WHERE {axis}_code IS NOT NULL AND {other}_code IS NULL
          ORDER BY label
            """)]
        finally:
            await db.close()
    except HTTPException:
        rows = _read_snapshot()
        field = "region" if dimension == "region" else "sector"
        key, label = f"{field}_code", f"{field}_label"
        distinct = sorted({(row[key], row[label]) for row in rows if row.get(key)},
                          key=lambda value: value[1].casefold())
        return [{"code": code, "label": name} for code, name in distinct]


async def observations(settings: Settings, dimension: str, entity_codes: list[str], indicator: str | None = None) -> list[dict]:
    if dimension not in ("region", "sector") or not entity_codes or len(entity_codes) > 30:
        return []
    try:
        db = await _connect(settings)
        try:
            rows = await facts(db, dimension, [indicator] if indicator else None, None, "year", entity_codes, 501)
        finally:
            await db.close()
        source_origin = "postgresql"
    except HTTPException:
        rows = _snapshot_observations(dimension, entity_codes, indicator)
        source_origin = "dvc_official_snapshot"
    dated = [row for row in rows if row["status"] == "observed" and row["value"] is not None]
    if not dated:
        return []
    latest = max(row["starts_on"] for row in dated)
    output = []
    for row in dated:
        if row["starts_on"] != latest:
            continue
        source = _source(row)
        source["origin"] = source_origin
        output.append({**row, "source_origin": source_origin, "source": source})
    return output


def _read_snapshot() -> list[dict]:
    if not SNAPSHOT.is_file():
        return []
    with SNAPSHOT.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        for key in ("catalog_url", "resource_url"):
            parsed = urlparse(row.get(key, ""))
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                raise ValueError("Le snapshot contient une provenance hors data.gov.ma.")
    return rows


def _snapshot_catalog() -> list[dict]:
    records = {}
    for row in _read_snapshot():
        dimension = "region" if row.get("region_code") else "sector" if row.get("sector_code") else None
        if not dimension:
            continue
        key = (row["indicator_code"], dimension, row.get("grain"), row.get("dataset_version_id"))
        entry = records.setdefault(key, {
            "code": row["indicator_code"], "label": row.get("indicator_label") or row["indicator_code"],
            "definition": row.get("indicator_definition"), "unit": row.get("unit"), "grain": row.get("grain"),
            "dimension": dimension, "catalog_url": row["catalog_url"], "resource_url": row["resource_url"],
            "dataset_version_id": row.get("dataset_version_id"), "sha256": row.get("sha256"),
            "source_origin": "dvc_official_snapshot", "periods": [],
        })
        entry["periods"].append(row["starts_on"])
    output = []
    for entry in records.values():
        entry["first_period"] = min(entry.pop("periods"), default=None)
        entry["last_period"] = max((row["starts_on"] for row in _read_snapshot()
                                    if row["indicator_code"] == entry["code"]), default=None)
        output.append(entry)
    return output


def _snapshot_observations(dimension: str, entity_codes: list[str], indicator: str | None) -> list[dict]:
    field = "region" if dimension == "region" else "sector"
    code_field, label_field = f"{field}_code", f"{field}_label"
    output = []
    for row in _read_snapshot():
        if row.get(code_field) not in entity_codes or row.get("status") != "observed":
            continue
        if indicator and row.get("indicator_code") != indicator:
            continue
        output.append({
            **row, "indicator_label": row.get("indicator_label") or row["indicator_code"],
            "starts_on": date.fromisoformat(row["starts_on"]), "value": Decimal(row["value"]),
            "entity": row[code_field], "entity_label": row[label_field],
            "source_resource_id": row["source_resource_id"], "dataset_id": row["dataset_id"],
            "dataset_version_id": row["dataset_version_id"], "quality_status": row.get("quality_status"),
        })
    return output


async def ml_status(settings: Settings) -> dict:
    from app.mlops.api import ml_status as get_status
    status = await get_status()
    return status.model_dump()
