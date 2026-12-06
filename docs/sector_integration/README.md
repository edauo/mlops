# Intégration sectorielle Beyond Numbers

Le périmètre de ce worktree couvre Industrie, Agriculture, Commerce extérieur et Tourisme. Les parseurs utilisent uniquement les fichiers Raw locaux reliés au `download_manifest.csv` data.gov.ma. Les fichiers sources restent immuables.

## Lancer les quatre parseurs

```powershell
python scripts/run_sector_integration.py
```

## Livrables générés

Pour chaque domaine, sous `data/processed/sector_integration/<domaine>/`:

- `inventory.csv` et `sheet_audit.csv`: inventaire des fichiers/feuilles et en-têtes temporels.
- `provenance_manifest.csv`: URL, identifiants data.gov.ma, SHA-256 et chemin Raw.
- `silver_observations.csv`: données normalisées avec provenance jusqu'à la cellule.
- `gold_candidates.csv`: structure de faits compatible avec les champs de la table Gold actuelle, complétée par `publication_status`.
- `quarantine.csv` et `quality_report.json`: exclusions, anomalies, couvertures et résumé de qualité.

## Règles d'intégration Gold

1. Consommer seulement les lignes `publication_status=CANDIDATE`; les lignes `REVIEW` exigent une décision sur la fréquence, la version ou le doublon.
2. Ne pas convertir les campagnes (`2015/16`) en années calendaires sans règle métier validée. Le Gold actuel ne sait pas représenter cette fréquence.
3. Les catégories natives (produits, marchés, destinations, cultures) sont des `category_key`; elles ne sont pas assimilées à des régions ou secteurs normalisés sans table de correspondance vérifiée.
4. Conserver les sources distinctes, les unités et les bases 2007/2014. Ne pas sommer les marges: les mesures sont marquées non additives.
5. Cette exécution ne lance aucun build Gold global, ne charge aucune base, ne modifie ni migrations, ni API, ni références DVC.

## Rapports par domaine

- [Industrie](industrie.md)
- [Agriculture](agriculture.md)
- [Commerce_Exterieur](commerce_exterieur.md)
- [Tourisme](tourisme.md)
