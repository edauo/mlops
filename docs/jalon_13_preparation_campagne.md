# Jalon 13/14 — préparation de campagne ML/MLOps

## Références

- Dernier commit portant la validation du snapshot Gold Jalon 12C : `89e9ba294ccd5c15c5065270afea4639dc33b0de`.
- Baseline code observée après corrections de diagnostic du script : `7edce80c57bf94b9aa084683c180a8e0d15566a9` (descendante du commit certifiant ci-dessus).
- Branche de départ : `integration/j12-consolidation`. `master` n'est pas modifiée.
- Gold certifié : 833 471 faits, SHA-256 des faits `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`; empreinte logique des clés `155ecd6a9c21cd84831128372f435a0d8d023215c5aab3a6bbfe60e3d885d638`.
- Pointeur DVC : `data/mlops/gold_snapshot.dvc`, manifeste DVC `179edad9d1eb67091c624cf3aa2f1464.dir`, 17 fichiers, taille déclarée 909 260 165 octets.

## État des vérifications après préparation locale

- Gold/API : le contrôle local fourni par l'utilisateur rapporte 833 471 faits, 0 doublon de grain, 0 source orpheline, 0 ligne REVIEW publiée, 7 endpoints Gold et `health/database=ok`.
- DVC : `dvc==3.67.1` installé. Le remote local du package a été utilisé pour les sept worktrees; chacun a 18 objets en cache (909 261 576 octets), le SHA-256 des faits correspond et `dvc status data/mlops/gold_snapshot.dvc` indique `Data and pipelines are up to date`.
- Dépendances : environnement partagé `C:\Users\mouad\Documents\ChatGPT\Projet mlops\.venv-ml-campaign`, Python 3.14.6; versions vérifiées : NumPy 2.5.4, pandas 3.1.1, scikit-learn 1.9.1, statsmodels 0.15.0, MLflow 3.16.1, Prefect 3.9.0, DVC 3.67.1. Chaque worktree référence ce venv par `.venv` junction et garde son propre DVC site cache, home Prefect, URI SQLite MLflow et répertoire d'artefacts.
- Composants existants inspectés : `app/mlops/{assessment,workflow,snapshot,cli,api}.py`, `configs/jalon_07_ml.json`, `dvc.yaml`, `dvc.lock`, `docs/jalon_13_audit_faisabilite_ml.md`. Le pipeline actuel évalue l'admissibilité mais ne constitue pas un pipeline d'entraînement; l'adaptateur snapshot est ancien schéma, les stages DVC historiques RAG/faisabilité ne sont pas autonomes. Le contrat de campagne est ajouté sans modifier ces composants centraux.

## Branches et isolation

Les sept branches démarrent du même commit préparatoire documenté par le bundle. La machine 2 étant indisponible, les sept worktrees sont maintenant exécutés localement sur une seule machine : `work-ml-gdp`, `work-ml-regions`, `work-mlops`, `work-ml-inflation`, `work-ml-unemployment`, `work-ml-credit` et `work-ml-anomalies`. Le package de transfert est conservé comme sauvegarde, mais ne fait plus partie du parcours actif.

Fichiers partagés en lecture seule pour les six chantiers modèles : `app/ml_contract/**`, `docs/jalon_13_contrat_ml_commun.md`, `docs/schemas/ml_evaluation_report.schema.json`, fichiers de lock et `data/mlops/gold_snapshot/**`. Ne jamais modifier ces chemins dans une branche modèle.

| Branche / worktree | Fichiers modifiables autorisés |
|---|---|
| `feature/ml-gdp` / `work-ml-gdp` | `models/gdp/**`, `configs/ml/gdp.*`, `data/ml/gdp/**`, `tests/ml/gdp/**`, `reports/ml/gdp/**`, `dvc.yaml` seulement si ajout de stage préfixé gdp sans toucher aux autres stages |
| `feature/ml-regions` / `work-ml-regions` | `models/regions/**`, `configs/ml/regions.*`, `data/ml/regions/**`, `tests/ml/regions/**`, `reports/ml/regions/**`, stage DVC préfixé regions |
| `feature/mlops-infrastructure` / `work-mlops` | `app/mlops/**`, `infrastructure/**`, `Dockerfile`, `docker-compose.yml`, configs de service, tests MLOps dédiés, docs MLOps; outputs uniquement sous `work/mlops-*` |
| `feature/ml-inflation` / `work-ml-inflation` | `models/inflation/**`, `configs/ml/inflation.*`, `data/ml/inflation/**`, `tests/ml/inflation/**`, `reports/ml/inflation/**`, stage DVC préfixé inflation |
| `feature/ml-unemployment` / `work-ml-unemployment` | `models/unemployment/**`, `configs/ml/unemployment.*`, `data/ml/unemployment/**`, `tests/ml/unemployment/**`, `reports/ml/unemployment/**`, stage DVC préfixé unemployment |
| `feature/ml-credit` / `work-ml-credit` | `models/credit/**`, `configs/ml/credit.*`, `data/ml/credit/**`, `tests/ml/credit/**`, `reports/ml/credit/**`, stage DVC préfixé credit |
| `feature/ml-anomalies` / `work-ml-anomalies` | `models/anomalies/**`, `configs/ml/anomalies.*`, `data/ml/anomalies/**`, `tests/ml/anomalies/**`, `reports/ml/anomalies/**`, stage DVC préfixé anomalies |

Chaque worktree doit garder sorties et caches distincts : `work/<mission>/`, `work/<mission>/dvc-cache`, `work/<mission>/mlflow/` et `work/<mission>/artifacts/`. MLflow SQLite/artefacts isolés par worktree et machine. Aucun chantier modèle ne modifie `app/mlops/**`, migrations Gold, fichiers Gold, frontend, API métier ou assistant.

## Capacité et arrêt

Ressources locales observées : 16 Go RAM déclarés, NVIDIA RTX 3050 avec 4 Go VRAM; au contrôle, la VRAM était libre (0 MiB utilisés). Les modèles retenus sont classiques et peuvent tourner sur CPU. Limite de départ : un entraînement actif; autoriser deux au maximum après observation de la RAM, VRAM, température et temps de réponse. Les sept worktrees et leurs données sont prêts; aucun modèle n'a été entraîné. Le script de préparation a terminé avec succès.

## MLOps TP1–TP11

Le chantier `feature/mlops-infrastructure` cartographie et implémente progressivement : suivi d'expériences et registry MLflow; versionnement données/modèles DVC; orchestration Prefect; pipeline reproductible; AutoML/low-code en comparaison contrôlée; XAI; API FastAPI avec validation et sécurité; Docker; déploiement Kubernetes local; consommation par application; qualité, reproductibilité et monitoring. Chaque composant est validé isolément et documente le TP visé. L'entraînement des six modèles reste dans les worktrees dédiés.

## Limites avant démarrage

Le commit de préparation est distinct de la certification Gold. Les contrôles Gold/PostgreSQL/API locaux fournis sont réussis. Les modèles et métriques restent absents à ce stade; la campagne est prête à démarrer, et aucune performance ne doit être annoncée avant des backtests chronologiques.
