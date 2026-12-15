"""Integration checks for the isolated market-domain parsers."""

from __future__ import annotations

import csv
import json
import re
import unittest
from pathlib import Path

import pytest

from app.data_pipeline.parsers import consommation, entrepreneuriat, immobilier

pytestmark = pytest.mark.requires_local_data("data/raw/download_manifest.csv")


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/processed/market_integration"
GOLD_COLUMNS = {
    "fact_key", "domain", "grain_key", "period_key", "indicator_key", "source_key",
    "geography_key", "sector_key", "category_key", "value", "value_raw", "unit",
    "source_row", "source_locator",
}


def _csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _assert_contract(test: unittest.TestCase, domain: str, expected_raw: int) -> tuple[dict, list[dict[str, str]], list[dict[str, str]]]:
    folder = OUTPUT / domain.lower()
    report = json.loads((folder / "quality_report.json").read_text(encoding="utf-8"))
    candidates = _csv(folder / "gold_candidates.csv")
    silver = _csv(folder / "silver_observations.csv")
    manifest = _csv(folder / "sha256_manifest.csv")
    test.assertEqual(report["raw_file_count"], expected_raw)
    test.assertEqual(report["raw_sha256_verified"], expected_raw)
    test.assertEqual(len(manifest), expected_raw)
    test.assertTrue(all(row["verified_against_download_manifest"] == "True" for row in manifest))
    test.assertEqual(len(silver), report["silver_rows"])
    test.assertEqual(len(candidates), report["gold_candidate_rows"])
    test.assertTrue(all(GOLD_COLUMNS <= set(row) for row in candidates))
    test.assertTrue(all(row["status"] == "CANDIDATE" for row in candidates))
    test.assertTrue(all(row["unit"] for row in candidates))
    test.assertTrue(all(re.fullmatch(r"[0-9a-f]{64}", row["fact_key"]) for row in candidates))
    test.assertTrue(all(row["source_locator"] == row["source_cell"] for row in candidates))
    test.assertTrue(all(row["source_url"].startswith("https://data.gov.ma/") for row in candidates))
    test.assertTrue((folder / "excluded_observations.csv").is_file())
    test.assertTrue((folder / "gold_dimensions.json").is_file())
    return report, silver, candidates


class MarketParserTests(unittest.TestCase):
    def test_consumption_series_and_gold_contract(self) -> None:
        report = consommation.parse()
        self.assertEqual(report["raw_sha256_verified"], 20)
        _, silver, candidates = _assert_contract(self, "consommation", 20)
        self.assertEqual(len(candidates), 1542)
        self.assertTrue(all(re.fullmatch(r"\d{4}", row["period"]) for row in candidates))
        self.assertTrue(all("chained-volume" in row["unit"] or "current prices" in row["unit"] for row in silver if row["status"] == "CANDIDATE"))
        self.assertTrue(all(row["metadata_resource_id"] for row in silver))


    def test_entrepreneurship_dedup_and_unit_review(self) -> None:
        report = entrepreneuriat.parse()
        self.assertEqual(report["raw_sha256_verified"], 7)
        _, silver, candidates = _assert_contract(self, "entrepreneuriat", 7)
        self.assertTrue(any(row["status"] == "REVIEW" and row["indicator_code"] == "projected_investment" and not row["unit"] for row in silver))
        self.assertTrue(any("Exact overlapping values match" in row["decision_reason"] for row in silver))
        self.assertTrue(any(row["unit"] == "jobs" for row in candidates))
        self.assertTrue(any(row["unit"] == "MDH" for row in candidates))
        # Insurers' balance sheets are filed under Assurances, not Entrepreneuriat.
        self.assertTrue(all(row["domain"] == "Assurances" for row in candidates
                            if row["indicator_key"].split(":", 1)[1].startswith("insurance_")))
        self.assertTrue(all(row["domain"] == "Entrepreneuriat" for row in candidates
                            if not row["indicator_key"].split(":", 1)[1].startswith("insurance_")))
        self.assertTrue(any(row["domain"] == "Entrepreneuriat" for row in candidates))


    def test_realty_outputs_unresolved_units_and_periods_as_review(self) -> None:
        report = immobilier.parse()
        self.assertEqual(report["raw_sha256_verified"], 16)
        _, silver, candidates = _assert_contract(self, "immobilier", 16)
        self.assertFalse(candidates)
        self.assertTrue(any(row["indicator_code"] == "average_agent_fee" and not row["unit"] and row["status"] == "REVIEW" for row in silver))
        self.assertTrue(any(row["indicator_code"].startswith("opci_balance_sheet:") and row["frequency"] == "semiannual" and row["status"] == "REVIEW" for row in silver))


if __name__ == "__main__":
    unittest.main()
