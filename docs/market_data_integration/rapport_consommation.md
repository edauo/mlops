# Rapport — Consommation

## Périmètre et audit

Les 20 ressources se composent de 10 feuilles `Data` et de 10 feuilles `Metadata` associées par titre exact de dataset. Chaque feuille Data a été contrôlée : série nationale simple ou tableau annuel par secteur/produit. Les années sont explicites dans les cellules d’en-tête; les unités et bases proviennent des métadonnées data.gov.ma correspondantes.

## Normalisation

- 1 542 observations annuelles, de 2007 à 2025 selon la série.
- Unités courantes : `million MAD (current prices)`.
- Unités en volume : `million MAD (chained-volume, base 2007)` ou `base 2014`, conformément aux intitulés/observations source.
- Les séries de prix courants, prix constants base 2007 et volume chaîné base 2014 restent des indicateurs distincts. Aucun recalage, déflateur ou rapprochement de base n’a été calculé.
- Les lignes de total et les composantes détaillées sont conservées avec `aggregation=non_additive`; ne pas sommer le total et les lignes qu’il recouvre.
- Aucun doublon logique de grain n’a été détecté dans les observations normalisées. Les ressources Metadata sont conservées dans l’inventaire et référencées depuis chaque ligne Silver par resource id, fichier, hash et cellule Metadata!B4 (unité).

## Résultat et usage marché

1 542 observations Silver et candidates Gold. Les séries disponibles décrivent les dépenses finales des ménages, administrations publiques et ISBL, ainsi que les consommations intermédiaires par secteur et les dépenses par produit. Elles sont utiles pour caractériser la demande agrégée, la structure de consommation et les intrants sectoriels; elles ne donnent pas les dépenses au niveau des ménages ni une segmentation géographique.

Voir `data/processed/market_integration/consommation/quality_report.json`, `silver_observations.csv`, `gold_candidates.csv`, `gold_dimensions.json`, `excluded_observations.csv` et `sha256_manifest.csv`.
