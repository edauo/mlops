# Jalon 13/14 — préparation de campagne ML/MLOps

## Références

- Dernier commit portant la validation du snapshot Gold Jalon 12C : `89e9ba294ccd5c15c5065270afea4639dc33b0de`.
- Baseline code observée après corrections de diagnostic du script : `7edce80c57bf94b9aa084683c180a8e0d15566a9` (descendante du commit certifiant ci-dessus).
- Branche de départ : `integration/j12-consolidation`. `master` n'est pas modifiée.
- Gold certifié : 833 471 faits, SHA-256 des faits `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`; empreinte logique des clés `155ecd6a9c21cd84831128372f435a0d8d023215c5aab3a6bbfe60e3d885d638`.
- Pointeur DVC : `data/mlops/gold_snapshot.dvc`, manifeste DVC `179edad9d1eb67091c624cf3aa2f1464.dir`, 17 fichiers, taille déclarée 909 260 165 octets.

## État des vérifications initiales

- Git : worktree `work-integration` propre sur `integration/j12-consolidation`; commits 7edce80, 53dd04d et 38258b0 sont postérieurs à la certification 89e9ba2. Les deux premiers ajoutent la validation native et corrigent la nullabilité de feuille source; le dernier améliore les messages d'échec API. La validation de bout en bout API indiquée dans le rapport reste à rejouer; ne pas annoncer l'API Gold comme entièrement certifiée.
- DVC : dépendance `dvc==3.67.1` est épinglée dans le lock, mais `dvc` n'est pas installé dans l'environnement courant. Le snapshot est présent; le cache/remote DVC attendu est configuré sous `work/`, chemin local et absent de Git. Le transfert reconstruira et vérifiera le remote à partir du snapshot emballé.
- Dépendances : projet Python 3.14; le lock du dépôt épingle MLflow 3.16.1, Prefect 3.9.0, NumPy 2.5.4, pandas 3.1.1, scikit-learn 1.9.1. Pour ETS/SARIMA, statsmodels 0.15.0 est ajouté à l'environnement campagne (version publiée avec wheels CPython 3.14 selon PyPI). Aucun paquet n'est installé ici pendant la préparation.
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

Ressources locales observées : 16 Go RAM déclarés, NVIDIA RTX 3050 avec 4 Go VRAM; au contrôle, la VRAM était libre. Les modèles retenus sont classiques et peuvent tourner sur CPU. Commencer avec un seul entraînement actif; après observation de la RAM, VRAM et temps de réponse, autoriser au plus deux si la machine reste stable. Ne pas lancer de jobs simultanés en aveugle. Le Gold est copié et son SHA-256 vérifié dans les sept worktrees. Aucun modèle n'a été entraîné. Les dépendances restent à installer : le DNS vers PyPI échoue dans l'environnement actuel. Le script `work-mlops/scripts/setup_machine1_ml.ps1` automatise la reprise; l'entraînement ne commence qu'après son succès et la validation DVC.

## MLOps TP1–TP11

Le chantier `feature/mlops-infrastructure` cartographie et implémente progressivement : suivi d'expériences et registry MLflow; versionnement données/modèles DVC; orchestration Prefect; pipeline reproductible; AutoML/low-code en comparaison contrôlée; XAI; API FastAPI avec validation et sécurité; Docker; déploiement Kubernetes local; consommation par application; qualité, reproductibilité et monitoring. Chaque composant est validé isolément et documente le TP visé. L'entraînement des six modèles reste dans les worktrees dédiés.

## Limites avant démarrage

Le commit code de préparation comprend le contrat et les prompts; il est distinct de la certification Gold. Le rapport Jalon 12C indique un échec d'assertion `/api/gold/indicators` après chargement PostgreSQL local; diagnostic nécessaire avant d'affirmer que les routes API sont validées. Les modèles et métriques sont absents à ce stade. Les stratégies de la campagne sont exploratoires jusqu'aux rapports de backtest.
