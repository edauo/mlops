"""Run the four isolated sector parsers; never invokes the shared Gold builder."""

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.data_pipeline.parsers import agriculture, commerce_exterieur, industrie, tourisme


def main() -> None:
    reports = [parser.run() for parser in
               (industrie, agriculture, commerce_exterieur, tourisme)]
    doc_root = ROOT / "docs/sector_integration"
    doc_root.mkdir(parents=True, exist_ok=True)
    domain_notes = {
        "Industrie": "Les séries couvrent notamment les mines/phosphates et les industries de transformation. Les classeurs de pêche maritime sont audités séparément; les tableaux sans périodicité explicite restent en quarantaine.",
        "Agriculture": "Les séries utiles portent sur les précipitations, superficies, cultures, comptes agricoles et pêche. Dans le classeur multithématique, seuls les onglets explicitement sectoriels sont retenus; la flotte 2022 reste hors des séries temporelles.",
        "Commerce_Exterieur": "Les flux d'exportation et d'importation aux prix courants ou constants restent distincts par base comptable (2007/2014). Les sous-totaux par produit et les exportations halieutiques gardent leur catégorie et leur unité d'origine.",
        "Tourisme": "Les nuitées par destination et marché, les lits par destination/catégorie, les recettes et les indicateurs sectoriels sont conservés. Les annuaires de guides et d'établissements sont exclus des séries économiques.",
    }
    for result in reports:
        domain = result["domain"]
        summary = json.loads((ROOT / "data/processed/sector_integration" / domain / "quality_report.json").read_text(encoding="utf-8"))
        inventory = result["inventory"]
        missing = [row for row in result["quarantine"] if row["reason"] == "manifest_resource_missing_from_worktree"]
        formats = Counter(row["format"] for row in inventory)
        measures = ", ".join(f"{key}: {value}" for key, value in summary["measure_types"].items())
        units = ", ".join(f"{key} ({value})" for key, value in summary["units"].items())
        lines = [f"# Audit — {domain}", "", "## Inventaire vérifié", "",
                 f"- Fichiers présents: {result['local_files']} sur {result['manifest_resources']} ressources au manifeste.",
                 f"- Formats: {', '.join(f'{key}={value}' for key, value in sorted(formats.items())) or 'aucun'}.",
                 f"- Feuilles analysées: {len(result['tables'])}; observations Silver: {len(result['silver'])}.",
                 f"- Empreintes SHA-256 conformes au manifeste: {summary['source_hash_mismatches'] == 0} (écarts: {summary['source_hash_mismatches']}).",
                 f"- Cellules temporelles: {summary['temporal_cells_observed']} valeurs reconnues sur {summary['temporal_cells_expected']} attendues; {summary['blank_or_non_numeric_temporal_cells']} vides ou non numériques.",
                 f"- Couverture des périodes reconnues: {summary['period_start_min']} à {summary['period_start_max']}.", "",
                 "## Indicateurs et traitement", "", domain_notes[domain], "",
                 f"Types de mesure détectés: {measures or 'aucun'}.",
                 f"Unités détectées: {units or 'aucune'}.",
                 f"Séries distinctes: {summary['indicators']}; candidats annuels Gold: {summary['candidate_observations']}; lignes à revoir: {summary['review_observations']}.", "",
                 "## Qualité, doublons et limites", "",
                 f"- Éléments mis en quarantaine: {summary['quarantined_items']} (voir `data/processed/sector_integration/{domain}/quarantine.csv`).",
                 f"- Chevauchements de séries avec valeurs divergentes: {result['overlap_conflicts']}; les observations concernées gardent leur source et sont marquées `REVIEW`.",
                 f"- Motifs de quarantaine: {', '.join(f'{key}={value}' for key, value in summary['quarantine_reasons'].items()) or 'aucun'}.",
                 "- Les séries de campagne (ex. 2015/16) et les conflits de sources ne sont pas publiables automatiquement dans le Gold annuel.",
                 "- Les observations sont des valeurs publiées d'origine; aucun total ni taux n'a été recalculé. `aggregation=non_additive` empêche de sommer des marges qui peuvent se recouvrir."]
        if missing:
            lines += ["", "Ressources prévues au manifeste mais absentes du worktree:", ""]
            lines += [f"- `{row['resource_id']}` — {row['dataset_title']} (statut source: {row['source_status']})." for row in missing]
        lines += ["", "## Provenance", "", f"Chaque observation contient l'URL data.gov.ma, les identifiants dataset/ressource, le chemin Raw, le SHA-256, la feuille, la ligne et la cellule source. Le Raw n'est pas modifié.", ""]
        slug = {"Commerce_Exterieur": "commerce_exterieur"}.get(domain, domain.lower())
        (doc_root / f"{slug}.md").write_text("\n".join(lines), encoding="utf-8")
    overview = ["# Intégration sectorielle Beyond Numbers", "",
                "Le périmètre de ce worktree couvre Industrie, Agriculture, Commerce extérieur et Tourisme. Les parseurs utilisent uniquement les fichiers Raw locaux reliés au `download_manifest.csv` data.gov.ma. Les fichiers sources restent immuables.", "",
                "## Lancer les quatre parseurs", "", "```powershell", "python scripts/run_sector_integration.py", "```", "",
                "## Livrables générés", "", "Pour chaque domaine, sous `data/processed/sector_integration/<domaine>/`:", "",
                "- `inventory.csv` et `sheet_audit.csv`: inventaire des fichiers/feuilles et en-têtes temporels.",
                "- `provenance_manifest.csv`: URL, identifiants data.gov.ma, SHA-256 et chemin Raw.",
                "- `silver_observations.csv`: données normalisées avec provenance jusqu'à la cellule.",
                "- `gold_candidates.csv`: structure de faits compatible avec les champs de la table Gold actuelle, complétée par `publication_status`.",
                "- `quarantine.csv` et `quality_report.json`: exclusions, anomalies, couvertures et résumé de qualité.", "",
                "## Règles d'intégration Gold", "",
                "1. Consommer seulement les lignes `publication_status=CANDIDATE`; les lignes `REVIEW` exigent une décision sur la fréquence, la version ou le doublon.",
                "2. Ne pas convertir les campagnes (`2015/16`) en années calendaires sans règle métier validée. Le Gold actuel ne sait pas représenter cette fréquence.",
                "3. Les catégories natives (produits, marchés, destinations, cultures) sont des `category_key`; elles ne sont pas assimilées à des régions ou secteurs normalisés sans table de correspondance vérifiée.",
                "4. Conserver les sources distinctes, les unités et les bases 2007/2014. Ne pas sommer les marges: les mesures sont marquées non additives.",
                "5. Cette exécution ne lance aucun build Gold global, ne charge aucune base, ne modifie ni migrations, ni API, ni références DVC.", "",
                "## Rapports par domaine", ""]
    for result in reports:
        domain = result["domain"]
        slug = "commerce_exterieur" if domain == "Commerce_Exterieur" else domain.lower()
        overview.append(f"- [{domain}]({slug}.md)")
    (doc_root / "README.md").write_text("\n".join(overview) + "\n", encoding="utf-8")
    print(json.dumps([
        {"domain": result["domain"], "local_files": result["local_files"],
         "manifest_resources": result["manifest_resources"], "sheets": len(result["tables"]),
         "silver_rows": len(result["silver"]),
         "gold_candidates": sum(r["publication_status"] == "CANDIDATE" for r in result["gold_candidates"]),
         "review_rows": sum(r["publication_status"] == "REVIEW" for r in result["gold_candidates"]),
         "quarantine": len(result["quarantine"]), "overlap_conflicts": result["overlap_conflicts"]}
        for result in reports], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
