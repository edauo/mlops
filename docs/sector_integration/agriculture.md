# Audit — Agriculture

## Inventaire vérifié

- Fichiers présents: 5 sur 5 ressources au manifeste.
- Formats: .xls=3, .xlsx=2.
- Feuilles analysées: 5; observations Silver: 2364.
- Empreintes SHA-256 conformes au manifeste: True (écarts: 0).
- Cellules temporelles: 2364 valeurs reconnues sur 2610 attendues; 246 vides ou non numériques.
- Couverture des périodes reconnues: 2004-01-01 à 2020-01-01.

## Indicateurs et traitement

Les séries utiles portent sur les précipitations, superficies, cultures, comptes agricoles et pêche. Dans le classeur multithématique, seuls les onglets explicitement sectoriels sont retenus; la flotte 2022 reste hors des séries temporelles.

Types de mesure détectés: flow: 180, measure: 997, rate: 802, stock: 385.
Unités détectées: % (776), MAD/tonne (12), kg/habitant/an (223), lits (6), milliers (103), milliers d'hectares (330), milliers de quintaux (287), milliers de tonnes (175), millions de MAD (67), mm (24), nombre (50), nuitées (6), quintaux/hectare (278), tonnes (27).
Séries distinctes: 340; candidats annuels Gold: 906; lignes à revoir: 1458.

## Qualité, doublons et limites

- Éléments mis en quarantaine: 4 (voir `data/processed/sector_integration/Agriculture/quarantine.csv`).
- Chevauchements de séries avec valeurs divergentes: 182; les observations concernées gardent leur source et sont marquées `REVIEW`.
- Motifs de quarantaine: no_recognized_period_header=1, out_of_domain_sheet=3.
- Les séries de campagne (ex. 2015/16) et les conflits de sources ne sont pas publiables automatiquement dans le Gold annuel.
- Les observations sont des valeurs publiées d'origine; aucun total ni taux n'a été recalculé. `aggregation=non_additive` empêche de sommer des marges qui peuvent se recouvrir.

## Provenance

Chaque observation contient l'URL data.gov.ma, les identifiants dataset/ressource, le chemin Raw, le SHA-256, la feuille, la ligne et la cellule source. Le Raw n'est pas modifié.
