from datetime import UTC, date, datetime

import asyncpg

from app.config import Settings
from app.data_pipeline.cnss import INDICATOR, VERSION
from app.data_pipeline.source import RawFile, Source


async def save_run(connection, source: Source, report: dict, version: int | None = None) -> None:
    await connection.execute(
        """INSERT INTO source_resource (id, dataset_id, catalog_url, resource_url, producer, license)
           VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT (id) DO NOTHING""",
        source.id, source.dataset, source.catalog, source.download, source.producer, source.license,
    )
    await connection.execute(
        """INSERT INTO pipeline_run VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)""",
        report["id"], source.id, version, report["started"], report["ended"], report["status"],
        report["files"], report["extracted"], report["validated"], report["rejected"],
        report["loaded"], report.get("error_code"),
    )
    await connection.executemany(
        "INSERT INTO data_quality_result (run_id, rule, status, detail) VALUES ($1,$2,$3,$4)",
        [(report["id"], check["rule"], check["status"], check["detail"]) for check in report["checks"]],
    )


async def persist(source: Source, raw: RawFile | None, rows: list[dict], report: dict) -> None:
    connection = await asyncpg.connect(**Settings().pipeline_database_parameters(), timeout=5, command_timeout=15)
    try:
        async with connection.transaction():
            if raw is None:
                await save_run(connection, source, report)
                return
            await connection.execute("SELECT pg_advisory_xact_lock(617114)")
            await connection.execute(
                """INSERT INTO source_resource VALUES ($1,$2,$3,$4,$5,$6)
                   ON CONFLICT (id) DO NOTHING""",
                source.id, source.dataset, source.catalog, source.download, source.producer, source.license,
            )
            version = await connection.fetchval(
                """INSERT INTO dataset_version
                   (source_resource_id, sha256, size_bytes, retrieved_at, transform_version)
                   VALUES ($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING RETURNING id""",
                source.id, raw.sha256, raw.size, datetime.fromisoformat(raw.retrieved_at), VERSION,
            )
            new_version = version is not None
            if not new_version:
                version = await connection.fetchval(
                    "SELECT id FROM dataset_version WHERE source_resource_id=$1 AND sha256=$2 AND transform_version=$3",
                    source.id, raw.sha256, VERSION,
                )
            period = await connection.fetchval(
                """INSERT INTO observation_period (grain, starts_on) VALUES ('year',$1)
                   ON CONFLICT (grain, starts_on) DO UPDATE SET grain=EXCLUDED.grain RETURNING id""",
                date.fromisoformat(rows[0]["period"]),
            )
            await connection.execute(
                "INSERT INTO indicator VALUES ($1,$2,$3,$4) ON CONFLICT (code) DO NOTHING",
                INDICATOR, "Entreprises déclarantes auprès de la CNSS", rows[0]["unit"],
                "Effectif annuel déclaré par région ou catégorie sectorielle, en ventilations distinctes.",
            )
            if new_version:
                for dimension in ("region", "sector"):
                    await connection.executemany(
                        f"INSERT INTO {dimension} VALUES ($1,$2) ON CONFLICT (code) DO NOTHING",
                        [(r["code"], r["label"]) for r in rows if r["dimension"] == dimension],
                    )
                await connection.executemany(
                    """INSERT INTO observation (dataset_version_id, indicator_code, period_id,
                       region_code, sector_code, status, value, source_locator)
                       VALUES ($1,$2,$3,$4,$5,$6,$7,$8)""",
                    [(version, INDICATOR, period, *expected(r)) for r in rows],
                )
            actual = await connection.fetch(
                """SELECT region_code, sector_code, status, value, source_locator
                   FROM observation WHERE dataset_version_id=$1 AND indicator_code=$2 AND period_id=$3""",
                version, INDICATOR, period,
            )
            count = await connection.fetchval(
                "SELECT count(*) FROM observation WHERE dataset_version_id=$1", version,
            )
            if count != len(rows) or {tuple(r.values()) for r in actual} != {expected(r) for r in rows}:
                raise ValueError("Contrôle post-chargement incohérent")
            result = {**report, "loaded": len(rows) if new_version else 0, "ended": datetime.now(UTC)}
            result["checks"] = [*report["checks"], {
                "rule": "postgres.observations", "status": "PASS", "detail": f"{count} observations vérifiées",
            }]
            await save_run(connection, source, result, version)
        report.update(result, dataset_version=version, observations_verified=count)
    finally:
        await connection.close()


def expected(row: dict) -> tuple:
    region = row["code"] if row["dimension"] == "region" else None
    sector = row["code"] if row["dimension"] == "sector" else None
    return region, sector, row["status"], row["value"], row["locator"]
