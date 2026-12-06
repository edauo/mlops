# Rapport — Immobilier

## Périmètre et audit

Les 16 ressources (empreintes vérifiées) comprennent 12 classeurs régionaux d’honoraires, un classeur régional/national, un bilan OPCI et deux annuaires téléphoniques des délégations Habitat. Les classeurs d’honoraires couvrent 2001–2019 ou 2001–2022 selon la région, avec les axes agglomération, type d’habitat et envergure. Plusieurs colonnes de période sont groupées sous deux blocs : montants moyens et indices.

## Normalisation et décisions

- Honoraires : 67 959 valeurs numériques ont été normalisées avec l’année et les axes d’origine. L’unité des montants n’est pas affichée dans ces fichiers; l’unité de référence des indices n’est pas spécifiée non plus. Les deux groupes sont donc conservés en Silver avec statut `REVIEW`, sans conversion en MAD ni définition d’une base d’indice.
- OPCI : les 30 postes de bilan sont explicitement en MDH, sur sept semestres de 2023-S1 à 2026-S1. Ils restent en `REVIEW` parce que le parseur de périodes Gold actuel n’accepte pas une période semestrielle et qu’un endpoint seul ferait perdre l’intervalle.
- 3 171 marqueurs non numériques, dont `-`, sont consignés dans `excluded_observations.csv`; aucune valeur n’a été imputée.
- Annuaires : exclus comme référence de contact, car ils ne contiennent pas de série économique.
- Les lignes totales/sous-totaux des tableaux d’honoraires sont conservées à leur grain et marquées non additives; ne pas les agréger avec leurs composantes.
- Le classeur régional/national est publié selon le système de pondération basé sur les nouveaux ménages (SPNM). Il chevauche les classeurs régionaux mais son schéma de pondération est une différence sémantique; aucune déduplication ni fusion n’a été supposée.

## Résultat et potentiel marché

68 148 observations Silver; zéro candidat Gold à ce stade. Les honoraires par ville, habitat, envergure et année sont potentiellement utiles pour comparer les marchés immobiliers locaux, mais ne doivent pas être convertis ni comparés comme montants tant que l’unité n’est pas confirmée. Les postes OPCI permettent un suivi du stock immobilier collectif une fois la période semestrielle prise en charge. Les futures sources certifiées peuvent servir à l’analyse du coût d’accès au logement et de l’activité immobilière locale; ce lot ne contient pas les prix de transaction ou loyers.

Voir `data/processed/market_integration/immobilier/quality_report.json`, `silver_observations.csv`, `gold_candidates.csv` (en-tête seulement), `gold_dimensions.json`, `excluded_observations.csv` et `sha256_manifest.csv`.
