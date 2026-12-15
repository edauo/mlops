import unittest

import pytest

from app.data_pipeline.parsers.sector_common import parse_domain

pytestmark = pytest.mark.requires_local_data("data/raw/download_manifest.csv")


DOMAINS = ("Industrie", "Agriculture", "Commerce_Exterieur", "Tourisme")
GOLD_DOMAINS = set(DOMAINS) | {"Energie", "Construction", "Transport_Logistique", "Numerique", "Assurances"}
GOLD_COLUMNS = {
    "fact_key", "domain", "grain_key", "period_key", "indicator_key", "source_key",
    "geography_key", "sector_key", "category_key", "value", "value_raw", "unit",
    "source_row", "source_locator", "publication_status",
}


class SectorParserTests(unittest.TestCase):
    def test_domain_inventory_and_source_lineage(self):
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                result = parse_domain(domain)
                self.assertGreater(result["local_files"], 0)
                self.assertEqual(len(result["inventory"]), result["local_files"])
                self.assertTrue(all(row["manifest_hash_match"] for row in result["inventory"]))
                self.assertTrue(result["silver"])
                for row in result["silver"]:
                    self.assertTrue(row["source_sha256"])
                    self.assertTrue(row["resource_id"])
                    self.assertTrue(row["source_locator"])
                    self.assertTrue(row["source_url"].startswith("https://data.gov.ma/"))
                    self.assertIn(row["status"], {"CANDIDATE", "REVIEW"})

    def test_gold_candidates_match_existing_fact_contract(self):
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                result = parse_domain(domain)
                for row in result["gold_candidates"]:
                    self.assertTrue(GOLD_COLUMNS.issubset(row))
                    # Multi-sector dashboards are split by section: a row may land in
                    # another Gold domain, but its indicator stays in that domain.
                    self.assertIn(row["domain"], GOLD_DOMAINS)
                    self.assertTrue(row["indicator_key"].startswith(row["domain"].lower() + ":"))
                    self.assertTrue(row["source_locator"])
                    self.assertIn(row["publication_status"], {"CANDIDATE", "REVIEW"})
                    if row["publication_status"] == "CANDIDATE":
                        self.assertTrue(row["period_key"].startswith("annual:"))
                        self.assertIsInstance(row["value"], float)

    def test_measure_types_and_units_are_explicit(self):
        allowed = {"stock", "flow", "rate", "index", "measure"}
        for domain in DOMAINS:
            with self.subTest(domain=domain):
                result = parse_domain(domain)
                for row in result["silver"]:
                    self.assertIn(row["measure_type"], allowed)
                    self.assertTrue(row["unit"])


if __name__ == "__main__":
    unittest.main()
