# Audit — Commerce_Exterieur

## Inventaire vérifié

- Fichiers présents: 17 sur 17 ressources au manifeste.
- Formats: .xlsx=17.
- Feuilles analysées: 17; observations Silver: 2480.
- Empreintes SHA-256 conformes au manifeste: True (écarts: 0).
- Cellules temporelles: 2480 valeurs reconnues sur 2480 attendues; 0 vides ou non numériques.
- Couverture des périodes reconnues: 2007-01-01 à 2025-01-01.

## Indicateurs et traitement

Les flux d'exportation et d'importation aux prix courants ou constants restent distincts par base comptable (2007/2014). Les sous-totaux par produit et les exportations halieutiques gardent leur catégorie et leur unité d'origine.

Types de mesure détectés: flow: 2480.
Unités détectées: millions de MAD (2240), tonnes (240).
Séries distinctes: 11; candidats annuels Gold: 1954; lignes à revoir: 526.

## Qualité, doublons et limites

- Éléments mis en quarantaine: 8 (voir `data/processed/sector_integration/Commerce_Exterieur/quarantine.csv`).
- Chevauchements de séries avec valeurs divergentes: 194; les observations concernées gardent leur source et sont marquées `REVIEW`.
- Motifs de quarantaine: no_recognized_period_header=8.
- Les séries de campagne (ex. 2015/16) et les conflits de sources ne sont pas publiables automatiquement dans le Gold annuel.
- Les observations sont des valeurs publiées d'origine; aucun total ni taux n'a été recalculé. `aggregation=non_additive` empêche de sommer des marges qui peuvent se recouvrir.

## Provenance

Chaque observation contient l'URL data.gov.ma, les identifiants dataset/ressource, le chemin Raw, le SHA-256, la feuille, la ligne et la cellule source. Le Raw n'est pas modifié.
