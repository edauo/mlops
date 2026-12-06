# Audit — Tourisme

## Inventaire vérifié

- Fichiers présents: 9 sur 10 ressources au manifeste.
- Formats: .csv=1, .xls=2, .xlsx=6.
- Feuilles analysées: 8; observations Silver: 625.
- Empreintes SHA-256 conformes au manifeste: True (écarts: 0).
- Cellules temporelles: 625 valeurs reconnues sur 630 attendues; 5 vides ou non numériques.
- Couverture des périodes reconnues: 2005-01-01 à 2020-01-01.

## Indicateurs et traitement

Les nuitées par destination et marché, les lits par destination/catégorie, les recettes et les indicateurs sectoriels sont conservés. Les annuaires de guides et d'établissements sont exclus des séries économiques.

Types de mesure détectés: flow: 258, measure: 22, rate: 127, stock: 218.
Unités détectées: % (127), lits (218), milliers (22), millions de MAD (22), nuitées (236).
Séries distinctes: 37; candidats annuels Gold: 541; lignes à revoir: 84.

## Qualité, doublons et limites

- Éléments mis en quarantaine: 3 (voir `data/processed/sector_integration/Tourisme/quarantine.csv`).
- Chevauchements de séries avec valeurs divergentes: 0; les observations concernées gardent leur source et sont marquées `REVIEW`.
- Motifs de quarantaine: manifest_resource_missing_from_worktree=1, no_recognized_period_header=1, reference_directory_not_economic_time_series=1.
- Les séries de campagne (ex. 2015/16) et les conflits de sources ne sont pas publiables automatiquement dans le Gold annuel.
- Les observations sont des valeurs publiées d'origine; aucun total ni taux n'a été recalculé. `aggregation=non_additive` empêche de sommer des marges qui peuvent se recouvrir.

Ressources prévues au manifeste mais absentes du worktree:

- `2c6e8d63-2c1d-45a6-a0a4-68a5645fdf17` — Activités sectorielles -Tourisme (statut source: FAILED).

## Provenance

Chaque observation contient l'URL data.gov.ma, les identifiants dataset/ressource, le chemin Raw, le SHA-256, la feuille, la ligne et la cellule source. Le Raw n'est pas modifié.
