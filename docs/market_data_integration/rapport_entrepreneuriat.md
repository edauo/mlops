# Rapport — Entrepreneuriat

## Périmètre et audit

Les 7 ressources Excel correspondent à 7 URL data.gov.ma; toutes les empreintes ont été vérifiées. Les feuilles comprennent un compte de patrimoine d’assurances/réassurances en MDH, une évolution de placements d’assureurs, deux tableaux de projets régionaux, un classeur à panneaux multiples sur investissement/emploi, un inventaire de liaisons télécoms et une seconde version du compte de patrimoine d’assurance.

Le compte d’assurance le plus long couvre 66 dates de fin de période du 1 décembre 2009 au 30 mars 2026. L’autre couvre 54 dates jusqu’au 20 mars 2023. Les deux sources concordent exactement sur leurs 30 dates communes et 42 postes communs. La version plus longue alimente les candidats; l’ancienne est conservée en Silver avec `REVIEW` et identifiée comme lineage doublon. Les lignes Actif/Passif et autres sous-totaux ne sont pas émises en faits autonomes afin d’éviter le double comptage.

## Normalisation et décisions

- Compte de patrimoine assurance : MDH explicitement indiqué; dates natives, fréquence trimestrielle, postes détaillés, mesure de stock, agrégation non additive. Les postes de la version longue sont candidats Gold.
- Placements des entreprises d’assurance : valeurs 2022–2024 en millions de dirhams, dimensions placements affectés/non affectés/total. La variation 2024/2023 n’est pas convertie en pourcentage car le tableau ne définit pas clairement le format de la variation comme unité indépendante.
- Projets validés CRUI 2021 : les six observations d’emplois directs par province ont une unité de compte explicite (`jobs`) et sont candidates Gold. Les six montants projetés restent `REVIEW` : aucune unité monétaire n’est déclarée dans le classeur.
- Tableau 2020 : exclu du candidat, car le tableau croisé mélange lignes de provinces, sous-totaux par activité, regroupements à libellé vide et marqueurs `NC`; un grain sans chevauchement n’a pas été certifié.
- Tableau d’investissement/emploi Drâa-Tafilalet : exclu du candidat, car les panneaux du tableau de bord juxtaposent différents axes et ne donnent pas un mapping complet de chaque valeur vers une unité et une dimension.
- Liaisons télécoms : exclues; unité, population de référence et sémantique des périodes ne sont pas explicitement documentées.

## Résultat

5 172 observations Silver; 2 844 candidats Gold; 7 exclusions de lignes/réserves de traitement. Les candidats couvrent les séries de bilan en MDH, les placements en millions de MAD, et l’emploi projeté en jobs. Ces signaux sont utiles comme contexte de financement/activité; ils ne mesurent pas directement le taux de création, la survie ou la demande adressable des startups.

Voir `data/processed/market_integration/entrepreneuriat/quality_report.json`, `silver_observations.csv`, `gold_candidates.csv`, `gold_dimensions.json`, `excluded_observations.csv` et `sha256_manifest.csv`.
