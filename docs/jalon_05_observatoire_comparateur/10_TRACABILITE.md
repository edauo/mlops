# 10 — Traçabilité

Les lectures interrogent `fact_economic_indicator`, `dataset_version`, `source_resource` et le référentiel `indicator`. Pour chaque indicateur, grain, période et ventilation, la lecture retient la dernière version chargée et visible, par date d’acquisition puis identifiant de version. Le filtre de catégories s’applique après la sélection de version. Il ne complète pas une version avec des données d’une autre version.

Une observation regroupe période, unité, catégorie, état, version, identifiants CKAN, source, cellule Excel, SHA-256 et version de transformation. Les scores retournent aussi les valeurs originales, le sens, le poids saisi, le poids normalisé, la valeur normalisée et la contribution. Les perturbations retournent les poids bruts et les rangs. L’interface conserve les références visibles dans les tableaux et les blocs sources.
