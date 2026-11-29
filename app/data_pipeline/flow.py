import argparse
import asyncio
import json
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from uuid import uuid4

from prefect import flow, get_run_logger, task
from prefect.cache_policies import NO_CACHE

from app.data_pipeline.cnss import VERSION, csv_bytes, extract, validate
from app.data_pipeline.source import ROOT, atomic_write, get_source, ingest, write_json
from app.data_pipeline.storage import persist


def retry_network(_task, _task_run, state) -> bool:
    error = state.result(raise_on_failure=False)
    if isinstance(error, HTTPError):
        return error.code == 429 or 500 <= error.code <= 599
    return isinstance(error, (URLError, TimeoutError))


download = task(ingest, name="Acquisition officielle", retries=2, retry_delay_seconds=3,
                retry_condition_fn=retry_network, cache_policy=NO_CACHE)
read = task(extract, name="Extraction des deux ventilations", cache_policy=NO_CACHE)
quality = task(validate, name="Standardisation et qualité", cache_policy=NO_CACHE)


@task(name="Chargement transactionnel et contrôles PostgreSQL", cache_policy=NO_CACHE)
def load(source, raw, rows, report):
    asyncio.run(persist(source, raw, rows, report))
    return report


@flow(name="Beyond Numbers — CNSS 2022", timeout_seconds=150, validate_parameters=False)
def run_pipeline(root: Path = ROOT / "data", offline: bool = False) -> dict:
    logger = get_run_logger()
    source = get_source()
    report = dict(id=uuid4(), started=datetime.now(UTC), status="FAIL", files=0,
                  extracted=0, validated=0, rejected=0, loaded=0, checks=[],
                  source=str(source.id), transform_version=VERSION)
    phase = "acquisition"
    try:
        raw, path, mode = download(source, root, offline)
        report.update(files=1, provenance=asdict(raw), acquisition=mode)
        manifest = path.with_suffix(".json")
        if not manifest.exists():
            write_json(manifest, {**asdict(raw), "source": str(source.id), "producer": source.producer,
                                  "catalog": source.catalog, "license": source.license})
        phase = "extraction"
        rows = read(path)
        details = sum(not row["total"] for row in rows)
        report["extracted"] = details
        atomic_write(root / "interim" / str(report["id"]) / "extraction.csv", csv_bytes(rows))
        phase = "quality"
        validated, report["checks"] = quality(rows)
        levels = {check["status"] for check in report["checks"]}
        if "FAIL" in levels:
            report["rejected"] = details
            raise ValueError("Contrôles qualité bloquants")
        report.update(status="WARNING" if "WARNING" in levels else "PASS", validated=len(validated))
        phase = "validated_output"
        output = root / "processed" / str(source.id) / raw.sha256 / VERSION / "validated.csv"
        atomic_write(output, csv_bytes(validated))
        phase = "postgresql"
        report["ended"] = datetime.now(UTC)
        report = load(source, raw, validated, report)
    except Exception as error:
        report.update(status="FAIL", error_code=f"{phase}.{type(error).__name__}", ended=datetime.now(UTC))
        report["checks"].append({"rule": f"failure.{phase}", "status": "FAIL", "detail": type(error).__name__})
        try:
            asyncio.run(persist(source, None, [], report))
        except Exception:
            logger.warning("Journal PostgreSQL indisponible. Rapport local conservé.")
        raise RuntimeError(f"Lot {report['id']} arrêté à l’étape {phase}") from None
    finally:
        report["duration_seconds"] = round((datetime.now(UTC) - report["started"]).total_seconds(), 3)
        write_json(root / "pipeline-reports" / f"{report['id']}.json", report)
        logger.info("Lot %s : %s, %d lignes ajoutées", report["id"], report["status"], report["loaded"])
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Rejouer une copie officielle vérifiée")
    offline = parser.parse_args().offline
    print(json.dumps(run_pipeline(offline=offline), ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
