"""Evidence-based ML suitability assessment; deliberately trains no model."""

from collections import defaultdict
from urllib.parse import urlparse


ALLOWED_HOSTS = {"data.gov.ma", "www.data.gov.ma"}


def assess_records(records: list[dict], policy: dict) -> dict:
    if not records:
        raise ValueError("Le snapshot ne contient aucune observation.")
    for row in records:
        for field in ("catalog_url", "resource_url"):
            parsed = urlparse(row.get(field, ""))
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                raise ValueError(f"Source externe non autorisée dans {field}.")

    groups = defaultdict(list)
    for row in records:
        dimension = "region" if row.get("region_code") else "sector" if row.get("sector_code") else "unknown"
        entity = row.get("region_code") or row.get("sector_code") or "unknown"
        groups[dimension].append(row)

    period_sets = defaultdict(set)
    indicators = set()
    series_points = defaultdict(set)
    unusable = 0
    for row in records:
        dimension = "region" if row.get("region_code") else "sector" if row.get("sector_code") else "unknown"
        entity = row.get("region_code") or row.get("sector_code") or "unknown"
        indicators.add(row.get("indicator_code"))
        period = str(row.get("starts_on"))
        period_sets[dimension].add(period)
        series_points[(dimension, entity, row.get("indicator_code"), row.get("grain"))].add(period)
        if (row.get("status") != "observed" or row.get("value") in (None, "")
                or row.get("quality_status") not in ("PASS", "WARNING")):
            unusable += 1

    dimensions = {}
    for dimension, rows in sorted(groups.items()):
        dimensions[dimension] = {
            "rows": len(rows),
            "entities": len({r.get("region_code") or r.get("sector_code") for r in rows}),
            "periods": sorted(period_sets[dimension]),
            "distinct_period_count": len(period_sets[dimension]),
        }
    max_history = max((len(points) for points in series_points.values()), default=0)
    max_entities_per_dimension = max((item["entities"] for item in dimensions.values()), default=0)
    feature_count = len(indicators)
    forecast_min = int(policy["forecast_min_periods_for_temporal_split"])
    cluster_min = int(policy["exploration_min_entities"])
    feature_min = int(policy["exploration_min_features"])

    quality_ready = unusable == 0
    forecasting_ready = max_history >= forecast_min and quality_ready
    classification_ready = False  # Le modèle analytique ne contient aucune étiquette cible.
    exploration_ready = max_entities_per_dimension >= cluster_min and feature_count >= feature_min and quality_ready
    reason_forecast = (
        f"Historique maximal observé: {max_history} période(s) par série; "
        f"le seuil projet de séparation temporelle est {forecast_min}."
    )
    return {
        "schema_version": "1",
        "decision": "CANDIDATE_READY" if forecasting_ready or classification_ready or exploration_ready else "NO_GO_MODEL_TRAINING",
        "application_state": "experimental_no_model",
        "model_candidate": None,
        "data": {
            "rows": len(records),
            "indicators": sorted(i for i in indicators if i),
            "indicator_count": feature_count,
            "dimensions": dimensions,
            "max_periods_per_series": max_history,
            "unusable_rows": unusable,
            "data_quality_gate": "PASS" if quality_ready else "BLOCKED",
            "source_hosts": sorted({urlparse(r["resource_url"]).hostname for r in records}),
            "dataset_versions": sorted({str(r.get("dataset_version_id")) for r in records}),
            "sha256": sorted({str(r.get("sha256")) for r in records}),
            "transform_versions": sorted({str(r.get("transform_version")) for r in records}),
        },
        "candidate_tasks": [
            {"name": "Prévision temporelle", "status": "blocked" if not forecasting_ready else "candidate",
             "reason": reason_forecast},
            {"name": "Classification", "status": "blocked" if not classification_ready else "candidate",
             "reason": "Aucune variable cible labellisée n'existe dans les tables analytiques."},
            {"name": "Clustering exploratoire", "status": "not_justified" if not exploration_ready else "candidate",
             "reason": f"{max_entities_per_dimension} entités au maximum par ventilation et {feature_count} indicateur(s); "
                       f"la règle exploratoire du projet demande au moins {cluster_min} entités et {feature_min} indicateurs."},
            {"name": "Détection d'anomalies", "status": "not_justified",
             "reason": "Une valeur extrême parmi des effectifs agrégés ne constitue pas une anomalie sans variables explicatives, référence comparable et validation métier."},
        ],
        "leakage_controls": [
            "Les ventilations régionale et sectorielle sont conservées séparément; aucune jointure entre marges n'est effectuée.",
            "Aucune séparation aléatoire ne transforme les catégories transversales en série temporelle.",
            "Aucune cible, caractéristique dérivée du futur, ni observation synthétique n'est introduite.",
        ],
        "recommendation": (
            "Ne pas entraîner ni exposer de modèle. Réauditer des séries pluriannuelles comparables ou un tableau "
            "multivarié réellement croisé publié sur data.gov.ma avant de rouvrir le gate ML."
        ),
        "policy": {
            "forecast_min_periods_for_temporal_split": forecast_min,
            "exploration_min_entities": cluster_min,
            "exploration_min_features": feature_min,
            "note": "Seuils conservateurs de gouvernance du projet, pas des règles statistiques universelles.",
        },
    }
