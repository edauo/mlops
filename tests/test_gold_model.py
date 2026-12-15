from pathlib import Path

import pytest

from app.data_pipeline.gold import build_financement_silver, build_records, period, silver_inventory


@pytest.mark.requires_local_data("data/raw/download_manifest.csv", "data/processed/lot1_cnss_consolidated")
def test_candidate_facts_have_unique_grain_and_source_lineage():
    facts, dims = build_records()
    certification = dims["specialist_certification"]
    assert certification["candidates_examined"] == 470107
    # 105 Agriculture rows were REVIEW only because a mislabelled multi-sector
    # block collided with another resource's indicator code (fixed in sector_common).
    assert certification["review"] == 2185
    assert certification["accepted"] + certification["rejected"] + certification["review"] == certification["candidates_examined"]
    assert len(facts) == 365654 + certification["accepted"]
    assert len({(row["source_key"], row["grain_key"]) for row in facts}) == len(facts)
    assert all(row["source_key"] in {s["source_key"] for s in dims["sources"]} for row in facts)
    assert all(row["source_locator"] and row["unit"] for row in facts)
    obi = [row for row in facts if row["domain"] == "Finances_Publiques"]
    assert len(obi) == 44
    assert {row["source_locator"] for row in obi} == {"OBI_DATA!row " + str(n) for n in range(2, 11)}
    assert any(row["indicator_key"].endswith("score_ouverture_budget")
               and abs(row["value"] - 19.15220069885254) < 1e-10
               and row["period_key"] == "annual:2006" for row in obi)
    assert {row["domain"] for row in facts} == {
        "CNSS", "CNSS_AMO", "CNSS_Prestations", "HCP_Chomage", "HCP_PIB", "HCP_Inflation",
        "Finances_Publiques", "Financement", "Construction", "Consommation", "Entrepreneuriat",
        "Agriculture", "Commerce_Exterieur", "Industrie", "Tourisme", "Assurances", "Demographie",
        "Energie", "Numerique", "Transport_Logistique"
    }
    assert not any(row["domain"] == "Education" for row in facts)
    by_domain = {domain: sum(row["domain"] == domain for row in facts)
                 for domain in {row["domain"] for row in facts}}
    assert by_domain["Construction"] == 457605  # 457568 + 37 DEPF BTP rows
    assert {domain: by_domain[domain] for domain in (
        "Consommation", "Entrepreneuriat", "Agriculture", "Commerce_Exterieur",
        "Industrie", "Tourisme", "Assurances", "Demographie", "Energie",
        "Numerique", "Transport_Logistique") } == {
        "Consommation": 1542, "Entrepreneuriat": 6, "Agriculture": 323,
        "Commerce_Exterieur": 1954, "Industrie": 392, "Tourisme": 639,
        "Assurances": 3116, "Demographie": 13, "Energie": 714,
        "Numerique": 1449, "Transport_Logistique": 169}
    agriculture_codes = {row["indicator_key"] for row in facts if row["domain"] == "Agriculture"}
    assert not [code for code in agriculture_codes
                if any(term in code for term in ("mines", "energie_et_eau", "transports_", "tourisme_",
                                                 "telecommunications", "assurance"))]
    assert not [row for row in facts if row["domain"] == "Entrepreneuriat"
                and "insurance" in row["indicator_key"]]
    assert sum(row["domain"].startswith("HCP_") for row in facts) == 352541
    assert sum(row["domain"] == "HCP_Chomage" for row in facts) == 6746
    assert sum(row["domain"] == "HCP_PIB" for row in facts) == 1951
    assert sum(row["domain"] == "HCP_Inflation" for row in facts) == 343844
    assert all(indicator["review_status"] == "CANDIDATE" for indicator in dims["indicators"])
    finance_periods = {row["period_key"]: row["frequency"] for row in dims["periods"]}
    finance = [row for row in facts if row["domain"] == "Financement"]
    assert any(finance_periods[row["period_key"]] == "quarterly" for row in finance)
    assert any(finance_periods[row["period_key"]] == "monthly" for row in finance)
    checks = dims["hcp_identity_checks"]
    assert len(checks) == 28
    assert sum(check["status"] == "REVIEW" for check in checks) == 6
    assert sum(check["status"] == "CANDIDATE" and check["dataset_match"]
               and check["title_match"] and check["data_hash_match"]
               and check["metadata_hash_match"] for check in checks) == 22
    assert all(check["resource_id"] != check["metadata_resource_id"] for check in checks)
    exclusion_keys = [row["exclusion_key"] for row in dims["exclusions"]]
    assert len(exclusion_keys) == len(set(exclusion_keys))
    assert len(exclusion_keys) == 6


def test_periods_keep_frequency_and_exact_dates():
    assert period("2022", "annual")[0] == "annual:2022"
    assert period("2020-Q2", "quarterly")[1:] == (__import__("datetime").date(2020, 4, 1), __import__("datetime").date(2020, 6, 30))
    assert period("2021-12-13", "daily")[0] == "daily:2021-12-13"


def test_gold_schema_preserves_missing_sheet_as_nullable_source_metadata():
    migration = Path("infrastructure/migrations/005_gold_optional_source_sheet.sql").read_text(encoding="utf-8")
    assert "ALTER COLUMN sheet_name DROP NOT NULL" in migration


@pytest.mark.requires_local_data("data/raw/download_manifest.csv")
def test_silver_is_inventory_only_with_full_audit_counts():
    inventory = silver_inventory()
    assert len(inventory) == 683
    assert sum(row["row_count"] for row in inventory) == 209731
    assert sum(row["parse_status"] == "SILVER" for row in inventory) == 123


@pytest.mark.requires_local_data("data/raw/download_manifest.csv")
def test_financement_parser_preserves_native_stocks_and_cell_lineage():
    cells, report = build_financement_silver()
    assert len(cells) == 12846
    assert sum(row["resource_id"] == "1f63c54b-b2ed-469c-8477-796b0d0ed07f" for row in cells) == 0
    assert len(report["sources"]) == 5
    assert all(row["unit"] == "MDH" and row["measure_type"] == "stock" for row in cells)
    assert all(row["aggregation"] == "non_additive" for row in cells)
    assert all(row["resource_id"] and row["dataset_id"] and row["source_url"] for row in cells)
    assert all(row["sha256"] and row["source_sheet"] and row["source_row"] and row["source_column"] for row in cells)
    assert len({(row["resource_id"], row["source_cell"]) for row in cells}) == len(cells)
    sample = next(row for row in cells if row["resource_id"] == "4253e55c-2ea3-4cfd-9161-ced6a6c4454e"
                  and row["source_cell"] == "B5")
    assert sample["unit"] == "MDH" and sample["period"] == "2006-12-31"
    assert sample["source_date_raw"] == "2006-12-13"
    assert sample["frequency"] == "quarterly"
    assert abs(sample["value"] - 101340.81044466216) < 1e-9

