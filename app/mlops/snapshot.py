"""Export a provenance-preserving snapshot of the latest qualified facts."""

import argparse
import asyncio
import csv
from pathlib import Path

import asyncpg

from app.config import Settings


FIELDS = [
    "indicator_code", "indicator_label", "indicator_definition", "grain", "starts_on",
    "region_code", "region_label", "sector_code", "sector_label",
    "status", "value", "unit", "source_locator", "source_resource_id", "dataset_id", "dataset_version_id",
    "catalog_url", "resource_url", "producer", "license", "sha256", "transform_version", "quality_status",
]


async def export_snapshot(output: Path) -> int:
    settings = Settings()
    connection = await asyncpg.connect(**settings.database_parameters(), timeout=3, command_timeout=10)
    try:
        rows = await connection.fetch("""
            WITH ranked AS (
                SELECT f.*, v.retrieved_at, s.dataset_id,
                       row_number() OVER (
                           PARTITION BY f.indicator_code, f.grain, f.starts_on, f.region_code, f.sector_code
                           ORDER BY v.retrieved_at DESC, f.dataset_version_id DESC
                       ) AS revision
                FROM fact_economic_indicator f
                JOIN dataset_version v ON v.id=f.dataset_version_id
                JOIN source_resource s ON s.id=f.source_resource_id
                WHERE (f.region_code IS NOT NULL AND f.sector_code IS NULL)
                   OR (f.region_code IS NULL AND f.sector_code IS NOT NULL)
            )
            SELECT r.indicator_code, r.indicator_label, i.definition AS indicator_definition,
                   r.grain, r.starts_on, r.region_code, r.region_label, r.sector_code, r.sector_label,
                   r.status, r.value, r.unit, r.source_locator, r.source_resource_id, r.dataset_id,
                   r.dataset_version_id, r.catalog_url, r.resource_url, r.producer, r.license, r.sha256,
                   r.transform_version, r.quality_status
            FROM ranked r JOIN indicator i ON i.code=r.indicator_code
            WHERE r.revision=1 ORDER BY r.indicator_code, r.grain, r.starts_on, r.region_code NULLS LAST,
                                                r.sector_code NULLS LAST
        """)
    finally:
        await connection.close()
    if not rows:
        raise RuntimeError("Aucun fait publié n'est disponible dans PostgreSQL.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows([dict(row) for row in rows])
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data/mlops/observations.csv"))
    args = parser.parse_args()
    count = asyncio.run(export_snapshot(args.output))
    print(f"Snapshot exporté: {count} lignes vers {args.output}")


if __name__ == "__main__":
    main()
