"""Read-only API for the published Gold observation contract."""

from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

import asyncpg
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field, model_validator

from app.config import Settings
from app.insights.metadata import indicator_metadata, semantic_overrides

router = APIRouter(prefix="/api/gold", tags=["Gold data"])
Code = Annotated[str, Field(min_length=1, max_length=256)]


@asynccontextmanager
async def connect(request: Request):
    settings: Settings = request.app.state.settings
    try:
        db = await asyncpg.connect(**settings.database_parameters(), timeout=5, command_timeout=60)
        try:
            yield db
        finally:
            await db.close(timeout=2)
    except (OSError, TimeoutError, asyncpg.PostgresConnectionError) as exc:
        raise HTTPException(503, "Entrepôt Gold momentanément indisponible.") from exc


@router.get("/domains")
async def domains(request: Request):
    async with connect(request) as db:
        rows = await db.fetch("""SELECT domain, count(*) AS observations,
            count(DISTINCT indicator_key) AS indicators, min(starts_on) AS first_period,
            max(ends_on) AS last_period FROM gold.v_observation GROUP BY domain ORDER BY domain""")
    return {"items": [dict(row) for row in rows]}


@router.get("/indicators")
async def indicators(request: Request,
    domain: Code | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0):
    async with connect(request) as db:
        rows = await db.fetch("""SELECT indicator_key, indicator, domain, measure_type, aggregation,
            unit, frequency, geography_scheme, sector_scheme, category_dimension,
            count(*) AS observations, min(starts_on) AS first_period, max(ends_on) AS last_period
            FROM gold.v_observation WHERE ($1::text IS NULL OR domain=$1)
            GROUP BY indicator_key, indicator, domain, measure_type, aggregation, unit, frequency,
              geography_scheme, sector_scheme, category_dimension
            ORDER BY domain, indicator, indicator_key LIMIT $2 OFFSET $3""", domain, limit, offset)
    overrides = semantic_overrides()
    items = [{**dict(row), **indicator_metadata(dict(row), overrides)} for row in rows]
    return {"items": items, "limit": limit, "offset": offset}


def filters(domain, indicator, geography, sector, category, start, end):
    return (domain, indicator, geography, sector, category, start, end)


OBS_SQL = """SELECT * FROM gold.v_observation
 WHERE ($1::text IS NULL OR domain=$1) AND ($2::text IS NULL OR indicator_key=$2)
 AND ($3::text IS NULL OR geography=$3) AND ($4::text IS NULL OR sector=$4)
 AND ($5::text IS NULL OR category=$5) AND ($6::date IS NULL OR starts_on >= $6)
 AND ($7::date IS NULL OR ends_on <= $7)
 ORDER BY starts_on, ends_on, domain, indicator_key, geography NULLS FIRST,
 sector NULLS FIRST, category NULLS FIRST, resource_id, source_row, fact_key
 LIMIT $8 OFFSET $9"""


@router.get("/observations")
async def observations(request: Request, domain: Code | None = None, indicator: Code | None = None,
    geography: Code | None = None, sector: Code | None = None, category: Code | None = None,
    start: date | None = None, end: date | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0):
    if start and end and start > end:
        raise HTTPException(422, "start doit précéder end.")
    async with connect(request) as db:
        rows = await db.fetch(OBS_SQL, *filters(domain, indicator, geography, sector, category, start, end), limit + 1, offset)
    return {"items": [dict(row) for row in rows[:limit]], "limit": limit, "offset": offset,
            "has_more": len(rows) > limit}


@router.get("/timeseries")
async def timeseries(request: Request, indicator: Code, domain: Code,
    geography: Code | None = None, sector: Code | None = None, category: Code | None = None,
    start: date | None = None, end: date | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 500):
    if sum(x is not None for x in (geography, sector, category)) > 1:
        raise HTTPException(422, "Choisir au plus une dimension native.")
    async with connect(request) as db:
        rows = await db.fetch("""SELECT * FROM gold.v_series_time WHERE domain=$1 AND indicator_key=$2
            AND ($3::text IS NULL OR geography=$3) AND ($4::text IS NULL OR sector=$4)
            AND ($5::text IS NULL OR category=$5) AND ($6::date IS NULL OR starts_on >= $6)
            AND ($7::date IS NULL OR ends_on <= $7)
            ORDER BY starts_on, ends_on, geography NULLS FIRST, sector NULLS FIRST,
              category NULLS FIRST, resource_id, source_row, fact_key LIMIT $8""",
            domain, indicator, geography, sector, category, start, end, limit)
    return {"items": [dict(row) for row in rows], "limit": limit}


class CompareRequest(BaseModel):
    indicator: Code
    domain: Code
    dimension: str
    values: Annotated[list[Code], Field(min_length=2, max_length=30)]
    start: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def validate_values(self):
        if self.dimension not in {"geography", "sector", "category"}:
            raise ValueError("dimension doit être geography, sector ou category")
        if len(set(self.values)) != len(self.values):
            raise ValueError("values doit contenir des éléments distincts")
        if self.start and self.end and self.start > self.end:
            raise ValueError("start doit précéder end")
        return self


@router.post("/compare")
async def compare(request: Request, query: CompareRequest):
    # Dimension is selected from a closed allowlist; all user values stay bind parameters.
    dimension = {"geography": "geography", "sector": "sector", "category": "category"}[query.dimension]
    async with connect(request) as db:
        rows = await db.fetch(f"""SELECT * FROM gold.v_observation WHERE domain=$1 AND indicator_key=$2
            AND {dimension}=ANY($3::text[]) AND ($4::date IS NULL OR starts_on >= $4)
            AND ($5::date IS NULL OR ends_on <= $5)
            ORDER BY starts_on, ends_on, {dimension}, resource_id, source_row, fact_key""",
            query.domain, query.indicator, query.values, query.start, query.end)
    compat = {(r["unit"], r["frequency"], r["geography_scheme"], r["sector_scheme"],
               r["category_dimension"], r["measure_type"], r["aggregation"]) for r in rows}
    seen = {r[dimension] for r in rows}
    if len(compat) > 1:
        raise HTTPException(422, "Comparaison refusée: unités, fréquences ou nomenclatures incompatibles.")
    missing = sorted(set(query.values) - seen)
    return {"dimension": dimension, "items": [dict(r) for r in rows], "missing_values": missing,
            "compatible": len(compat) == 1, "aggregation": None,
            "note": "Valeurs au grain source; aucune agrégation ni sommation implicite."}


@router.get("/sources")
async def sources(request: Request, domain: Code | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0):
    async with connect(request) as db:
        rows = await db.fetch("""SELECT DISTINCT domain, resource_id, dataset_id, source_url,
            file_path, sha256, sheet_name FROM gold.v_observation
            WHERE ($1::text IS NULL OR domain=$1)
            ORDER BY domain, resource_id, sha256, sheet_name LIMIT $2 OFFSET $3""", domain, limit, offset)
    return {"items": [dict(row) for row in rows], "limit": limit, "offset": offset}


@router.get("/quality")
async def quality(request: Request):
    async with connect(request) as db:
        rows = await db.fetch("""SELECT domain, count(*) AS published_observations,
            count(*) FILTER (WHERE unit IS NULL OR unit='') AS missing_units,
            count(*) FILTER (WHERE source_url IS NULL OR sha256 IS NULL OR source_locator IS NULL) AS missing_lineage,
            count(*) FILTER (WHERE review_status <> 'CANDIDATE') AS review_published
            FROM gold.v_observation GROUP BY domain ORDER BY domain""")
        staged = await db.fetchrow("""SELECT count(*) AS tables,
            count(*) FILTER (WHERE publication_status <> 'published') AS not_published
            FROM gold.stg_silver_inventory""")
    return {"domains": [dict(row) for row in rows], "silver_inventory": dict(staged),
            "publication_filter": "gold.v_observation expose CANDIDATE only"}

