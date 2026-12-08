# Beyond Numbers — Contrat commun ML (v1.0)

Statut : préparatoire, gelé avant tout entraînement. Référence Gold : Jalon 12C, commit `89e9ba294ccd5c15c5065270afea4639dc33b0de`. Référence de code de campagne : branche d'intégration après validation préparatoire, documentée dans `docs/jalon_13_preparation_campagne.md`.

## Invariants

- Source économique admise : uniquement Gold certifié dérivé de `data.gov.ma`. Ne jamais lire PostgreSQL pendant un entraînement.
- Le Gold, son registre de certification et ses fichiers ne sont jamais édités par un chantier ML. Les données analytiques dérivées vivent sous `data/ml/` et sont versionnées séparément par DVC.
- Grain minimal d'une observation : indicateur, période canonique, géographie, secteur, catégorie, source et valeur/unité du Gold. N'agréger aucune dimension sans règle sémantique certifiée.
- Stock, flux, taux, indice, prix courant/constant, base, CVS et fréquence sont des attributs sémantiques obligatoires; les séries incompatibles restent séparées.
- Les dates de période ne prouvent pas la date de publication. En l'absence d'une date de disponibilité point-in-time, aucun prédicteur externe contemporain n'est admissible.
- Split aléatoire interdit. Aucun entraînement avant que la préparation, les worktrees, les environnements et ce contrat soient validés.

## Lecture et identité stable

Entrée : snapshot `data/mlops/gold_snapshot/build/` vérifié par SHA-256, jamais une requête DB. L'adaptateur conserve les colonnes d'origine et valide les nombres de faits et le schéma avant conversion analytique. Une ligne est identifiée par `series_id` (SHA-256 des champs sémantiques normalisés, sérialisés en JSON UTF-8 trié) + `period_key`; toute collision ou doublon est bloquant. Le `series_id` inclut au minimum indicateur, fréquence, unité, géographie, secteur, catégorie, base, ajustement saisonnier, type stock/flux/taux/indice et source quand celle-ci change la définition.

Dataset long canonique : `series_id, indicator_id, period_key, period_start, frequency, value, unit, geography_id, sector_id, category_id, source_id, semantic_type, price_basis, seasonal_adjustment, source_available_at, gold_commit, gold_sha256`. Champs indisponibles restent null et sont signalés; ils ne sont pas inférés.

## Profilage, calendriers et unités

Pour chaque série, produire un manifeste lisible : fréquence attendue, calendrier observé/attendu, bornes, nombre de points, doublons, trous, dates irrégulières, changements d'unité, valeurs constantes, ruptures connues et profondeur exploitable après transformations. Mensuel = mois calendaires, trimestriel = trimestres calendaires; annuel séparé. Aucun remplissage/interpolation silencieux. Toute conversion d'unité doit avoir une fonction documentée et un test de conservation.

## Features et cible

Le contrat de feature engineering est une fonction déterministe `transform(train_history, forecast_origin, config)`; elle n'accède jamais aux observations postérieures à l'origine. Les décalages, différences, fenêtres roulantes et transformations sont définis par fréquence et calculés sans regarder le futur. Les statistiques de normalisation sont ajustées sur le train seulement. Pour l'inflation, le YoY est `100 * (IPC_t / IPC_t-12 - 1)` sur la même définition CPI, avec calendrier mensuel continu. Les stocks financiers ne sont pas additionnés entre périodes ni mélangés aux flux de nouveaux crédits.

## Découpage, backtest et fuite

Définir avant modélisation une fenêtre initiale minimale, les horizons et origines de validation, puis un test final chronologique tenu à l'écart. Backtest à origines glissantes ou expansives, avec horizons fixés par cas d'usage. Vérifier automatiquement : `max(train_period) < origin`, aucune feature horodatée après origine, aucun chevauchement série/période train-test non prévu, aucune statistique ajustée sur validation/test, aucune cible future dans les features, aucun scaler fit global, et reproductibilité des index. Chaque échec bloque l'entraînement.

## Modèles, métriques et promotion

Comparer chaque candidat aux baselines définies dans la mission. Rapporter MAE, RMSE, MASE quand la baseline saisonnière est définie, métrique d'erreur en unités de la cible, nombre de folds et couverture. MAPE/sMAPE seulement si le dénominateur est défini et sûr. Métriques d'abord par `series_id`, horizon et origine; agrégats macro-moyenne par série et micro-moyenne pondérée par nombre d'observations, explicitement étiquetés. Pour anomalies sans labels, ne pas fabriquer précision/rappel; présenter score, taux d'alertes, cas revus et limites. Champion seulement si amélioration hors échantillon répétée, stabilité acceptable et absence de régression majeure par sous-groupe; baseline conservée sinon.

## Reproductibilité, expérience et prédiction

Seeds explicites par expérience (défaut `20261208`), versions Python/dépendances, CPU/GPU et identifiant machine (`COMPUTERNAME` + empreinte locale non sensible) enregistrés. Nom MLflow : `beyond-numbers/<domaine>/<cible>/<frequence>/<horizon-set>/<branche>`. Chaque run enregistre commit Git, référence/empreinte Gold, version DVC, SHA-256 dataset dérivé, intervalles train/validation/test, origines/folds, hyperparamètres, seed, machine, versions, métriques et artefacts. Bases MLflow séparées par machine et worktree; aucun merge SQLite.

Convention model : `models/<domain>/<target>/<frequency>/<model_name>/<run_id>/model.joblib` (ou format natif explicitement déclaré), plus `signature.json`, `input_example.json`, `model_card.md`, environnement et checksum. Entrée de prédiction : JSON contenant `series_id`, `forecast_origin`, `horizon`, `frequency`, `unit`, `history[{period_key,value}]`, `model_version`; sortie : `series_id, forecast_origin, target_period, horizon, prediction, unit, model_version, interval_low?, interval_high?`. Les champs optionnels ne sont présents que s'ils sont réellement calculés.

## Rapport, DVC et export

Rapport JSON valide le schéma `docs/schemas/ml_evaluation_report.schema.json`; rapport humain donne périmètre, exclusions, profil, protocole, résultats par série/fold, agrégats, baseline, stabilité, explicabilité et limites. DVC versionne les datasets dérivés, profils, splits, rapports et modèles (pas le Gold canonique réécrit). Export portable par mission : `git.bundle`, `mlflow_export/` (runs, paramètres, métriques, artefacts, signatures), `models/`, `datasets/`/hash DVC, `manifest.sha256`, `README_TRANSFER.md`. Pas de `.env`, clés, DB, venv, cache temporaire ni rapports d'audit volumineux.

## Horizons et garde-fous de la campagne

- Inflation YoY CPI mensuel : 1, 3, 6 mois; naïf dernière valeur et saisonnier, ETS/SARIMA/Ridge.
- Chômage trimestriel comparable : 1, 4 trimestres; naïf et saisonnier lag 4, ETS/SARIMA/Ridge. Séries annuelles restent exploratoires.
- Financement : encours mensuels/trimestriels certifiés par famille; ETS/SARIMA/Ridge; ne pas agréger stocks ni les confondre avec nouveaux crédits.
- PIB : PIB trimestriel volume chaîné CVS primaire, ETS/SARIMA seulement; historique maximal 50 trimestres.
- Régions : K-Means, classification hiérarchique, PCA descriptive sur un millésime et schéma géographique comparables; quantifier variables communes et stabilité. Pas de conclusion robuste avec n≈12 sans preuves.
- Anomalies : MAD, z-score roulant, résidus STL robustes; Isolation Forest en complément sur matrice dense; tenir compte des ruptures/fréquences; pas de labels/métriques supervisées inventés.

## Exécution et ressources

Machine unique pour la campagne actuelle : 16 Go RAM, RTX 3050 4 Go. Les candidats retenus sont des modèles statistiques/classiques, exécutés CPU par défaut; ne mobiliser la VRAM que si un besoin démontré le justifie. Limite initiale : un seul entraînement actif. Après mesure RAM/VRAM/température/durée et stabilité, autoriser deux jobs actifs au maximum. Les sept tâches gardent des répertoires distincts pour `work/`, caches, DVC, MLflow et artefacts. Arrêt en cas d'écart Gold, d'empreinte, de version DVC, de branche ou de contrat.
