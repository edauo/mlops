# Audit — Industrie

## Inventaire vérifié

- Fichiers présents: 5 sur 8 ressources au manifeste.
- Formats: .xls=2, .xlsx=3.
- Feuilles analysées: 5; observations Silver: 385.
- Empreintes SHA-256 conformes au manifeste: True (écarts: 0).
- Cellules temporelles: 385 valeurs reconnues sur 401 attendues; 16 vides ou non numériques.
- Couverture des périodes reconnues: 2006-01-01 à 2020-01-01.

## Indicateurs et traitement

Les séries couvrent notamment les mines/phosphates et les industries de transformation. Les classeurs de pêche maritime sont audités séparément; les tableaux sans périodicité explicite restent en quarantaine.

Types de mesure détectés: flow: 144, measure: 44, rate: 197.
Unités détectées: % (180), MAD/tonne (39), milliers de tonnes (109), millions de MAD (57).
Séries distinctes: 55; candidats annuels Gold: 163; lignes à revoir: 222.

## Qualité, doublons et limites

- Éléments mis en quarantaine: 4 (voir `data/processed/sector_integration/Industrie/quarantine.csv`).
- Chevauchements de séries avec valeurs divergentes: 33; les observations concernées gardent leur source et sont marquées `REVIEW`.
- Motifs de quarantaine: manifest_resource_missing_from_worktree=3, no_recognized_period_header=1.
- Les séries de campagne (ex. 2015/16) et les conflits de sources ne sont pas publiables automatiquement dans le Gold annuel.
- Les observations sont des valeurs publiées d'origine; aucun total ni taux n'a été recalculé. `aggregation=non_additive` empêche de sommer des marges qui peuvent se recouvrir.

Ressources prévues au manifeste mais absentes du worktree:

- `62bc41a4-e575-48d0-8783-499965eb26a7` — Activités sectorielles-Industries de transformation (statut source: FAILED).
- `08c44f2e-c9a8-41ab-8c19-a9c421013d87` — Activités sectorielles-Industries de transformation (statut source: FAILED).
- `69f24d44-e483-4c7c-ba41-6c5ced54e6ac` — Industrie de transformation 2011 (statut source: FAILED).

## Provenance

Chaque observation contient l'URL data.gov.ma, les identifiants dataset/ressource, le chemin Raw, le SHA-256, la feuille, la ligne et la cellule source. Le Raw n'est pas modifié.
