# 06 — Modèle analytique

Le schéma J3 est conservé. `region`, `sector`, `observation_period`, `indicator`, `source_resource` et `dataset_version` donnent le contexte des faits `observation`. La migration `002_pipeline.sql` ajoute les tables `pipeline_run`, `data_quality_result` et la vue `fact_economic_indicator`.

Le grain d'une ligne est version, indicateur, période et dimension. Le bloc régional porte un code région et un secteur NULL. Le bloc sectoriel porte un code secteur et une région NULL. La vue ajoute le libellé, l'unité, le SHA-256, la source, le statut qualité du dernier chargement réussi de cette version et la cellule d'origine. Elle conserve l'historique et ne somme pas les dimensions. Une analyse doit filtrer une version et une dimension.

Les clés étrangères et l'unicité PostgreSQL du grain assurent l'intégrité des observations. Les index existants couvrent indicateur et période. La migration ajoute des index pour consulter les lots par source et par version.
