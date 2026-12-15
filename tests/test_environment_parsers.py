"""Local-only validation for the six Beyond Numbers environment parsers."""

import csv
import json
import unittest
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl
import pytest
import xlrd

from app.data_pipeline.parsers import (
    assurances,
    demographie,
    education,
    energie,
    numerique,
    transport_logistique,
)

pytestmark = pytest.mark.requires_local_data("data/raw/download_manifest.csv")


ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("Assurances", assurances.build, 11),
    ("Demographie", demographie.build, 1),
    ("Education", education.build, 30),
    ("Energie", energie.build, 4),
    ("Numerique", numerique.build, 7),
    ("Transport_Logistique", transport_logistique.build, 3),
]


def read_source_cells(path: Path, rows: list[dict]):
    """Read candidate cells in one workbook open, avoiding N workbook reloads."""
    refs = [(row["source_sheet"], row["source_cell"].split("!")[-1].strip("'")) for row in rows]
    if path.suffix.casefold() == ".xlsx":
        workbook = openpyxl.load_workbook(path, data_only=True, read_only=True, keep_links=False)
        try:
            return [workbook[sheet][reference].value for sheet, reference in refs]
        finally:
            workbook.close()
    workbook = xlrd.open_workbook(path, on_demand=True)
    try:
        values = []
        for sheet_name, reference in refs:
            sheet = workbook.sheet_by_name(sheet_name)
            letters = "".join(char for char in reference if char.isalpha())
            row = int("".join(char for char in reference if char.isdigit()))
            column = 0
            for letter in letters:
                column = column * 26 + ord(letter.upper()) - 64
            values.append(sheet.cell_value(row - 1, column - 1))
        return values
    finally:
        workbook.release_resources()


class EnvironmentParserTests(unittest.TestCase):
    def verify_domain(self, domain, builder, expected_files):
        report = builder(ROOT)
        out = ROOT / "data/processed/environment" / domain
        with (out / "silver.csv").open(encoding="utf-8-sig", newline="") as stream:
            silver = list(csv.DictReader(stream))
        with (out / "gold_candidates.csv").open(encoding="utf-8-sig", newline="") as stream:
            candidates = list(csv.DictReader(stream))
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))

        self.assertEqual(report["raw_file_count"], expected_files)
        self.assertEqual(manifest["raw_file_count"], expected_files)
        self.assertEqual(len(silver), report["silver_observation_count"])
        self.assertEqual(len(candidates), report["gold_candidate_count"])
        self.assertTrue(all(row["status"] == "CANDIDATE" for row in candidates))
        self.assertTrue(all(urlsplit(row["source_url"]).hostname in {"data.gov.ma", "www.data.gov.ma"}
                            for row in silver))
        self.assertTrue(all(row["source_cell"] and row["source_sha256"] for row in silver))
        keys = [(row["resource_id"], row["source_sheet"], row["source_cell"]) for row in silver]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(report["duplicate_source_cells"], 0)
        self.assertEqual(report["duplicate_grains"], 0)

        by_file = {}
        for row in candidates:
            by_file.setdefault(row["source_file"], []).append(row)
        for relative_path, source_rows in by_file.items():
            values = read_source_cells(ROOT / relative_path, source_rows)
            for row, value in zip(source_rows, values, strict=True):
                converted_fraction = row["value_raw"].startswith("fraction_source=")
                expected = float(row["value"]) / 100 if domain == "Demographie" or converted_fraction else float(row["value"])
                self.assertAlmostEqual(float(value), expected, places=7)

        self.assertTrue(manifest["silver_path"].endswith(f"{domain}/silver.csv"))
        self.assertTrue(manifest["gold_candidates_path"].endswith(f"{domain}/gold_candidates.csv"))


def _make_test(domain, builder, expected_files):
    def test(self):
        self.verify_domain(domain, builder, expected_files)
    return test


for _domain, _builder, _expected_files in CASES:
    setattr(EnvironmentParserTests, f"test_{_domain.lower()}", _make_test(_domain, _builder, _expected_files))
