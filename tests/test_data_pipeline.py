import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4
from zipfile import BadZipFile

import asyncpg
import pytest
from openpyxl import Workbook

from app.config import Settings
from app.data_pipeline import storage
from app.data_pipeline.cnss import REGIONS, SECTORS, extract, validate
from app.data_pipeline.source import ROOT, RawFile, get_source, ingest, official_url


@pytest.fixture
def synthetic_workbook(tmp_path):
    path = tmp_path / "synthetic-only.xlsx"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Fixture synthétique"
    for title, labels in (("Par Région Administrative", REGIONS), ("Par Secteur d’activité", SECTORS)):
        sheet.append([title])
        sheet.merge_cells(start_row=sheet.max_row, start_column=1, end_row=sheet.max_row, end_column=3)
        sheet.append([None, "Nombre des entreprises déclarantes 2022", "EN%"])
        for label in labels:
            sheet.append([label, 60 // len(labels), 1 / len(labels)])
        sheet.append(["Total", 60, 1])
    workbook.save(path)
    return path


def test_extract_two_margins(synthetic_workbook):
    rows = extract(synthetic_workbook)
    observations, checks = validate(rows)
    assert len(rows) == 24
    assert len(observations) == 22
    assert all(c["status"] == "PASS" for c in checks)
    assert observations[0]["locator"].startswith("'Fixture synthétique'!B")


def test_missing_is_not_zero(synthetic_workbook):
    rows = extract(synthetic_workbook)
    rows[0]["value"] = None
    observations, checks = validate(rows)
    assert observations[0]["status"] == "missing"
    assert observations[0]["value"] is None
    assert {c["status"] for c in checks} == {"PASS", "WARNING"}


def test_duplicate_and_invalid_values(synthetic_workbook):
    rows = extract(synthetic_workbook)
    rows[0].update(label=rows[1]["label"], value=-1)
    _, checks = validate(rows)
    assert {c["rule"] for c in checks if c["status"] == "FAIL"} >= {"region.coverage", "region.values"}


def test_corrupt_xlsx(tmp_path):
    path = tmp_path / "synthetic-corrupt.xlsx"
    path.write_bytes(b"synthetic corrupt bytes")
    with pytest.raises(BadZipFile):
        extract(path)


@pytest.mark.parametrize("url", ["http://data.gov.ma/", "https://data.gov.ma.example.org/", "https://data.gov.ma@elsewhere.example/"])
def test_provenance_rejects_other_hosts(url):
    with pytest.raises(ValueError, match="data.gov.ma"):
        official_url(url)


def test_offline_requires_official_cache(tmp_path):
    with pytest.raises(FileNotFoundError):
        ingest(get_source(), tmp_path, offline=True)


@pytest.mark.skipif(os.environ.get("MEI_TEST_POSTGRES") != "1", reason="PostgreSQL de test non activé")
def test_atomic_load_and_replay(monkeypatch, synthetic_workbook):
    schema = "synthetic_test_" + uuid4().hex
    parameters = Settings().database_parameters()
    monkeypatch.setattr(storage, "Settings", lambda: type("TestSettings", (), {
        "database_parameters": lambda self: {**parameters, "server_settings": {"search_path": schema}},
    })())
    source = get_source()
    rows, checks = validate(extract(synthetic_workbook))

    def report():
        return dict(id=uuid4(), started=datetime.now(UTC), ended=datetime.now(UTC), status="PASS",
                    files=1, extracted=22, validated=22, rejected=0, loaded=0, checks=checks)

    async def test_in_schema():
        connection = await asyncpg.connect(**parameters, server_settings={"search_path": schema})
        try:
            await connection.execute(f"CREATE SCHEMA {schema}")
            for migration in sorted((ROOT / "infrastructure/migrations").glob("*.sql")):
                await connection.execute(migration.read_text(encoding="utf-8"))
            synthetic = RawFile("1" * 64, 1, datetime.now(UTC).isoformat(), source.download)
            with pytest.raises(asyncpg.UniqueViolationError):
                await storage.persist(source, synthetic, [*rows, rows[0]], report())
            assert await connection.fetchval("SELECT count(*) FROM dataset_version") == 0
            assert await connection.fetchval("SELECT count(*) FROM observation") == 0
            first, second = report(), report()
            await storage.persist(source, synthetic, rows, first)
            await storage.persist(source, synthetic, rows, second)
            assert (first["loaded"], second["loaded"]) == (22, 0)
            assert first["dataset_version"] == second["dataset_version"]
            assert await connection.fetchval("SELECT count(*) FROM fact_economic_indicator") == 22
        finally:
            await connection.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            await connection.close()

    asyncio.run(test_in_schema())
