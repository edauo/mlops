from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

import asyncpg
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field, model_validator

from app.analytics import comparison, missing_periods, sensitivity, temporal_metrics
from app.config import Settings

router = APIRouter(prefix="/api", tags=["Observatoire économique"])
Dimension = Literal["region", "sector"]
Grain = Literal["year", "quarter", "month"]
Code = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^[a-z0-9_-]+$")]


@asynccontextmanager
async def connect(request: Request):
    settings: Settings = request.app.state.settings
    try:
        connection = await asyncpg.connect(**settings.database_parameters(), timeout=3, command_timeout=8)
        try:
            yield connection
        finally:
            await connection.close(timeout=2)
    except (OSError, TimeoutError, asyncpg.PostgresConnectionError) as error:
        raise HTTPException(503, "Données analytiques momentanément indisponibles.") from error


def side(dimension: Dimension) -> tuple[str, str]:
    return ("region", "sector") if dimension == "region" else ("sector", "region")


SQL_FACTS = """
    WITH scoped AS (
        SELECT f.*, v.retrieved_at, s.dataset_id,
               dense_rank() OVER (PARTITION BY f.indicator_code, f.grain, f.starts_on
                                  ORDER BY v.retrieved_at DESC, v.id DESC) AS revision
        FROM fact_economic_indicator f
        JOIN dataset_version v ON v.id = f.dataset_version_id
        JOIN source_resource s ON s.id = f.source_resource_id
        WHERE f.{axis}_code IS NOT NULL AND f.{other}_code IS NULL
          AND ($1::text[] IS NULL OR f.indicator_code = ANY($1))
          AND ($2::date IS NULL OR f.starts_on = $2)
          AND ($3::text IS NULL OR f.grain = $3)
    )
    SELECT id, dataset_version_id, indicator_code, indicator_label, grain, starts_on,
           {axis}_code AS entity, {axis}_label AS entity_label, status, value, unit,
           source_locator, source_resource_id, dataset_id, catalog_url, resource_url, producer,
           license, sha256, transform_version, quality_status, retrieved_at
    FROM scoped WHERE revision = 1 AND ($4::text[] IS NULL OR {axis}_code = ANY($4))
    ORDER BY starts_on, indicator_code, entity LIMIT $5 OFFSET $6
"""


async def facts(connection, dimension, indicators, period, grain, entities, limit=501, offset=0):
    axis, other = side(dimension)
    return [dict(row) for row in await connection.fetch(
        SQL_FACTS.format(axis=axis, other=other), indicators, period, grain, entities, limit, offset,
    )]


async def catalog(request: Request, code: str | None = None) -> list[dict]:
    async with connect(request) as db:
        result = await db.fetch("""
            SELECT i.code, i.label, i.definition, i.unit, f.grain,
                   CASE WHEN f.region_code IS NOT NULL THEN 'region' ELSE 'sector' END AS dimension,
                   array_agg(DISTINCT f.starts_on ORDER BY f.starts_on) AS periods,
                   f.source_resource_id, s.dataset_id, f.producer, f.catalog_url, f.resource_url,
                   f.dataset_version_id, f.sha256, f.transform_version, f.license, f.quality_status,
                   v.retrieved_at
            FROM fact_economic_indicator f
            JOIN indicator i ON i.code=f.indicator_code
            JOIN dataset_version v ON v.id=f.dataset_version_id
            JOIN source_resource s ON s.id=f.source_resource_id
            WHERE (($1::text IS NULL) OR i.code=$1)
              AND ((f.region_code IS NULL) <> (f.sector_code IS NULL))
            GROUP BY i.code, f.grain, dimension, f.source_resource_id, s.dataset_id, f.producer,
                     f.catalog_url, f.resource_url, f.dataset_version_id, f.sha256, f.transform_version,
                     f.license, f.quality_status, v.retrieved_at
            ORDER BY i.code, dimension, v.retrieved_at DESC, f.dataset_version_id DESC, f.grain
        """, code)
    rows = [dict(row) for row in result]
    for row in rows:
        row["limitations"] = ["Les ventilations régionales et sectorielles sont indépendantes.",
                              "Une observation agrégée ne permet pas d’estimer la rentabilité d’un projet."]
    return rows


@router.get("/indicators", summary="Catalogue des indicateurs et des versions publiées")
async def indicators(request: Request):
    return await catalog(request)


@router.get("/indicators/{code}", summary="Métadonnées d’un indicateur")
async def indicator(code: Code, request: Request):
    rows = await catalog(request, code)
    if not rows:
        raise HTTPException(404, "Indicateur inconnu.")
    return rows


async def entities_for(request: Request, dimension: Dimension):
    axis, other = side(dimension)
    async with connect(request) as db:
        return [dict(row) for row in await db.fetch(f"""
            SELECT DISTINCT {axis}_code AS code, {axis}_label AS label
            FROM fact_economic_indicator
            WHERE {axis}_code IS NOT NULL AND {other}_code IS NULL
            ORDER BY label, code
        """)]


@router.get("/regions")
async def regions(request: Request):
    return await entities_for(request, "region")


@router.get("/activity-sectors")
async def sectors(request: Request):
    return await entities_for(request, "sector")


@router.get("/observations", summary="Observations paginées sur une seule ventilation")
async def observations(request: Request, indicator: Code, dimension: Dimension, period: date,
                       grain: Grain = "year", entity: Annotated[list[Code] | None, Query(max_length=50)] = None,
                       limit: Annotated[int, Query(ge=1, le=500)] = 100,
                       offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    async with connect(request) as db:
        rows = await facts(db, dimension, [indicator], period, grain, entity, limit + 1, offset)
    return {"items": rows[:limit], "offset": offset, "limit": limit, "has_more": len(rows) > limit}


@router.get("/timeseries", summary="Série, lacunes et variations disponibles")
async def timeseries(request: Request, indicator: Code, dimension: Dimension, entity: Code,
                     grain: Grain = "year"):
    async with connect(request) as db:
        rows = await facts(db, dimension, [indicator], None, grain, [entity])
    if len(rows) > 500:
        raise HTTPException(422, "Série trop longue pour ce contrat.")
    gaps = missing_periods([row["starts_on"] for row in rows], grain)
    reason, result = None, None
    if len(rows) < 2:
        reason = "Deux périodes compatibles sont nécessaires."
    elif gaps or any(row["status"] != "observed" or row["value"] is None for row in rows):
        reason = "Série incomplète. Les variations ne sont pas calculées."
    elif len({(row["source_resource_id"], row["unit"], row["transform_version"]) for row in rows}) != 1:
        reason = "Sources, unités ou transformations différentes. Revue de compatibilité requise."
    else:
        first, last = rows[0], rows[-1]
        result = temporal_metrics(first["value"], last["value"], first["starts_on"], last["starts_on"], grain)
    compatible = len({(row["source_resource_id"], row["unit"], row["transform_version"]) for row in rows}) <= 1
    return {"items": rows, "missing_periods": gaps, "metrics": result, "reason": reason, "compatible": compatible}


class Criterion(BaseModel):
    indicator: Code
    weight: Annotated[float, Field(ge=0, le=1000000, allow_inf_nan=False)] = 1
    direction: Literal["max", "min"] = "max"


class ComparisonRequest(BaseModel):
    dimension: Dimension
    period: date
    grain: Grain = "year"
    entities: Annotated[list[Code], Field(min_length=2, max_length=30)]
    criteria: Annotated[list[Criterion], Field(min_length=1, max_length=10)]

    @model_validator(mode="after")
    def distinct(self):
        if len(set(self.entities)) != len(self.entities):
            raise ValueError("Les éléments doivent être distincts.")
        if len({item.indicator for item in self.criteria}) != len(self.criteria):
            raise ValueError("Les critères doivent être distincts.")
        if not any(item.weight > 0 for item in self.criteria):
            raise ValueError("Au moins un poids doit être strictement positif.")
        return self


async def comparison_data(request: Request, query: ComparisonRequest):
    async with connect(request) as db:
        rows = await facts(db, query.dimension, [item.indicator for item in query.criteria],
                           query.period, query.grain, query.entities)
    return {(row["indicator_code"], row["entity"]): row for row in rows}


@router.post("/comparisons", summary="Comparaison descriptive ou score multicritère compatible")
async def compare(request: Request, query: ComparisonRequest):
    return comparison(query.entities, query.criteria, await comparison_data(request, query))


@router.post("/comparisons/sensitivity", summary="Perturbation de chaque poids positif de ±20 %")
async def compare_sensitivity(request: Request, query: ComparisonRequest):
    return sensitivity(query.entities, query.criteria, await comparison_data(request, query))
