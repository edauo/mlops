"""Create small, deterministic, series-complete pilot datasets from certified Gold."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.ml_contract.core import GOLD_FACT_SHA256, series_id, sha256_file

FIELDS = [
    "series_id", "domain", "indicator_key", "indicator_label", "period_key",
    "period_start", "frequency", "value", "unit", "geography_key",
    "sector_key", "category_key", "category_label", "source_key",
    "semantic_type", "aggregation", "base_year", "source_available_at",
    "fact_key", "gold_sha256",
]


def read_dimension(path: Path, key: str) -> dict[str, dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return {row[key]: row for row in csv.DictReader(stream)}


def canonical_period(period: dict[str, str]) -> tuple[str, str, str]:
    frequency = period["frequency"]
    start = date.fromisoformat(period["starts_on"])
    if frequency == "monthly":
        return f"{start.year:04d}-{start.month:02d}", f"{start.year:04d}-{start.month:02d}-01", frequency
    if frequency == "quarterly":
        quarter = (start.month - 1) // 3 + 1
        first_month = 3 * (quarter - 1) + 1
        return f"{start.year:04d}Q{quarter}", f"{start.year:04d}-{first_month:02d}-01", frequency
    if frequency == "annual":
        return f"{start.year:04d}", f"{start.year:04d}-01-01", frequency
    raise ValueError(f"Unsupported frequency in Gold: {frequency}")


def stable_id(row: dict[str, str], indicator: dict[str, str]) -> str:
    return series_id(
        {
            "indicator": row["indicator_key"],
            "frequency": row["frequency"],
            "unit": row["unit"],
            "geography": row["geography_key"],
            "sector": row["sector_key"],
            "category": row["category_key"],
            "base": indicator.get("base_year", ""),
            "seasonal_adjustment": "unknown",
            "semantic_type": indicator.get("measure_type", "unknown"),
            "source_definition": indicator.get("definition", ""),
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace-root", type=Path, required=True)
    args = parser.parse_args()
    workspace = args.workspace_root.resolve()
    gold = workspace / "work-integration" / "data" / "mlops" / "gold_snapshot" / "build"
    fact_path = gold / "fact_observation.csv"
    actual_gold_hash = sha256_file(fact_path)
    if actual_gold_hash != GOLD_FACT_SHA256:
        raise SystemExit(f"Gold SHA-256 mismatch: {actual_gold_hash}")

    indicators = read_dimension(gold / "dim_indicator.csv", "indicator_key")
    periods = read_dimension(gold / "dim_period.csv", "period_key")
    categories = read_dimension(gold / "dim_category.csv", "category_key")
    geographies = read_dimension(gold / "dim_geography.csv", "geography_key")

    inflation_id = "HCP_Inflation:Indice des prix à la consommation (Mensuel) (Base 100 2017)"
    unemployment_sex_id = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le sexe (Trimestriel)"
    unemployment_area_id = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le milieu (Trimestriel)"
    gdp_id = "HCP_PIB:Décomposition du PIB (CVS) aux prix de l'année precedente chainés (Trimestrielle Base 2014)"
    credit_mortgage_id = "Financement:credit_objet_terme:Crédits  immobiliers"
    credit_consumption_id = "Financement:credit_objet_terme:Crédits à la consommation"

    selected: dict[str, dict[str, str]] = {}
    rules = {
        "inflation": "CPI mensuel Base 2017, catégorie (GR) GENERAL; National, Casablanca, Marrakech, Rabat",
        "unemployment": "Deux tables trimestrielles séparées; ensemble/sexe (Total, Féminin, Masculin) et ensemble/milieu (National, Rural, Urbain)",
        "credit": "Encours immobiliers et de crédits à la consommation trimestriels; série bancaire mensuelle exclue car calendrier incomplet (257/262 mois, 5 absences)",
        "gdp": "PIB national trimestriel CVS en volume chaîné Base 2014, catégorie Produit intérieur brut PIB",
        "regions": "CNSS 2022; indicateurs régionaux communs, sans agrégation supplémentaire",
    }

    with fact_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != [
            "fact_key", "domain", "grain_key", "period_key", "indicator_key", "source_key",
            "geography_key", "sector_key", "category_key", "value", "value_raw", "unit",
            "source_row", "source_locator",
        ]:
            raise SystemExit("Unexpected Gold fact schema")
        for fact in reader:
            indicator = indicators.get(fact["indicator_key"])
            period = periods.get(fact["period_key"])
            if not indicator or not period:
                continue
            category_label = categories.get(fact["category_key"], {}).get("label", "")
            label = indicator["label"]
            mission = None
            if (
                fact["indicator_key"] == inflation_id
                and period["frequency"] == "monthly"
                and category_label in {
                    "National | (GR) GENERAL", "Casablanca | (GR) GENERAL",
                    "Marrakech | (GR) GENERAL", "Rabat | (GR) GENERAL",
                }
            ):
                mission = "inflation"
            elif fact["indicator_key"] == unemployment_sex_id and category_label in {
                "Ensemble | Total", "Ensemble | Féminin", "Ensemble | Masculin",
            }:
                mission = "unemployment"
            elif fact["indicator_key"] == unemployment_area_id and category_label in {
                "Ensemble | National", "Ensemble | Rural", "Ensemble | Urbain",
            }:
                mission = "unemployment"
            elif (
                fact["indicator_key"] == gdp_id
                and category_label == "Produit intérieur brut PIB"
                and period["frequency"] == "quarterly"
            ):
                mission = "gdp"
            elif fact["indicator_key"] in {credit_mortgage_id, credit_consumption_id} and period["frequency"] == "quarterly":
                mission = "credit"
            elif (
                fact["domain"] == "CNSS"
                and fact["indicator_key"] in {
                    "CNSS:entreprises_declarantes", "CNSS:salaries_declares",
                    "CNSS:masse_salariale",
                }
                and fact["period_key"] == "annual:2022"
                and geographies.get(fact["geography_key"], {}).get("level") == "region"
            ):
                mission = "regions"
            if mission is None:
                continue

            canonical_key, period_start, frequency = canonical_period(period)
            dimensions = {
                "fact_key": fact["fact_key"],
                "domain": fact["domain"],
                "indicator_key": fact["indicator_key"],
                "indicator_label": label,
                "period_key": canonical_key,
                "period_start": period_start,
                "frequency": frequency,
                "value": fact["value"],
                "unit": fact["unit"],
                "geography_key": fact["geography_key"],
                "sector_key": fact["sector_key"],
                "category_key": fact["category_key"],
                "category_label": category_label,
                "source_key": fact["source_key"],
                "semantic_type": indicator.get("measure_type", "unknown"),
                "aggregation": indicator.get("aggregation", "unknown"),
                "base_year": indicator.get("base_year", ""),
                "source_available_at": "",
                "gold_sha256": actual_gold_hash,
            }
            dimensions["series_id"] = stable_id(dimensions, indicator)
            selected[f"{mission}|{dimensions['series_id']}|{canonical_key}"] = dimensions

    records = list(selected.values())
    by_mission: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in records:
        # Recover mission from the exact deterministic selection predicates.
        if row["domain"] == "HCP_Inflation":
            mission = "inflation"
        elif row["domain"] == "HCP_Chomage":
            mission = "unemployment"
        elif row["domain"] == "HCP_PIB":
            mission = "gdp"
        elif row["domain"] == "Financement":
            mission = "credit"
        else:
            mission = "regions"
        by_mission[mission].append(row)

    # Regions are admitted only when the same 12 geography keys exist for all selected indicators.
    region_rows = by_mission.get("regions", [])
    region_indicators = ("CNSS:entreprises_declarantes", "CNSS:salaries_declares", "CNSS:masse_salariale")
    region_sets = {
        indicator: {r["geography_key"] for r in region_rows if r["indicator_key"] == indicator}
        for indicator in region_indicators
    }
    common_regions = set.intersection(*region_sets.values()) if region_sets else set()
    if len(common_regions) != 12:
        by_mission["regions"] = []
        rules["regions"] += f"; non retenu car intersection de régions={len(common_regions)} (12 exigées)"
    else:
        expected_pairs = {(region, indicator) for region in common_regions for indicator in region_indicators}
        actual_pairs = {(r["geography_key"], r["indicator_key"]) for r in region_rows if r["geography_key"] in common_regions}
        if actual_pairs != expected_pairs:
            raise SystemExit("Regional sample does not contain the complete region × indicator matrix")
        rules["regions"] += "; 3 indicateurs bruts seulement; clustering exploratoire, pas de conclusion robuste"
        by_mission["regions"] = [r for r in region_rows if r["geography_key"] in common_regions]

    # A third, separate anomaly sample reuses three eligible source histories.
    anomaly_keys = {
        "inflation": next((r["series_id"] for r in by_mission["inflation"] if r["category_label"] == "National | (GR) GENERAL"), None),
        "unemployment": next((r["series_id"] for r in by_mission["unemployment"] if r["category_label"] == "Ensemble | Total"), None),
        "credit": next((r["series_id"] for r in by_mission["credit"] if r["indicator_key"] == credit_mortgage_id), None),
    }
    anomaly_records = [r for r in records if r["series_id"] in set(anomaly_keys.values())]
    by_mission["anomalies"] = anomaly_records
    rules["anomalies"] = "Trois historiques réutilisés sans labels: CPI national, chômage ensemble-total, encours immobilier trimestriel"

    profile: dict[str, object] = {
        "gold_sha256": actual_gold_hash,
        "gold_reference_commit": "89e9ba294ccd5c15c5065270afea4639dc33b0de",
        "selection_method": "Deterministic semantic allowlist; retain every observation of each selected series; no row sampling or imputation.",
        "source_available_at": "not present in the certified Gold snapshot; no external predictors admitted",
        "missions": {},
    }
    for mission, rows in by_mission.items():
        rows.sort(key=lambda row: (row["series_id"], row["period_start"], row["fact_key"]))
        unique_series = {row["series_id"] for row in rows}
        info = {
            "selection_rule": rules.get(mission, ""),
            "rows": len(rows),
            "series": len(unique_series),
            "entities": len({row["geography_key"] for row in rows if row["geography_key"]}),
            "indicators": len({row["indicator_key"] for row in rows}),
            "frequencies": sorted({row["frequency"] for row in rows}),
            "period_min": min((row["period_key"] for row in rows), default=None),
            "period_max": max((row["period_key"] for row in rows), default=None),
            "series_manifest": [],
        }
        for sid in sorted(unique_series):
            srows = [row for row in rows if row["series_id"] == sid]
            periods_for_series = [r["period_key"] for r in srows]
            if len(periods_for_series) != len(set(periods_for_series)):
                raise SystemExit(f"Duplicate series-period grain: {mission}/{sid}")
            info["series_manifest"].append({
                "series_id": sid,
                "indicator_key": srows[0]["indicator_key"],
                "category_label": srows[0]["category_label"],
                "unit": srows[0]["unit"],
                "frequency": srows[0]["frequency"],
                "rows": len(srows),
                "start": periods_for_series[0],
                "end": periods_for_series[-1],
                "source_key_count": len({r["source_key"] for r in srows}),
            })
        profile["missions"][mission] = info
        if mission == "anomalies":
            output = workspace / "work-ml-anomalies" / "data" / "ml" / mission / "pilot"
        else:
            folder = {"gdp": "work-ml-gdp", "regions": "work-ml-regions", "credit": "work-ml-credit", "inflation": "work-ml-inflation", "unemployment": "work-ml-unemployment"}[mission]
            output = workspace / folder / "data" / "ml" / mission / "pilot"
        output.mkdir(parents=True, exist_ok=True)
        with (output / "sample.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        info["dataset_sha256"] = sha256_file(output / "sample.csv")
        (output / "profile.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Make the sample series available to the anomaly worktree as a separate derived dataset.
    out = workspace / "work-ml-anomalies" / "data" / "ml" / "anomalies" / "pilot"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "sample.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(sorted(anomaly_records, key=lambda row: (row["series_id"], row["period_start"])))
    # Replace anomaly row/series summary with the exact anomaly output properties.
    profile["missions"]["anomalies"]["rows"] = len(anomaly_records)
    profile["missions"]["anomalies"]["series"] = len({r["series_id"] for r in anomaly_records})
    profile["missions"]["anomalies"]["dataset_sha256"] = sha256_file(out / "sample.csv")
    (out / "profile.json").write_text(json.dumps(profile["missions"]["anomalies"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report = workspace / "work-mlops" / "reports" / "ml_pilot" / "sample_manifest.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "gold_sha256": actual_gold_hash,
        "missions": {name: {key: value for key, value in details.items() if key != "series_manifest"} for name, details in profile["missions"].items()},
        "report": str(report),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
