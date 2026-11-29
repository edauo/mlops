# 06 — MLflow et DVC

## MLflow

L'expérience `Beyond Numbers - Jalon 7 - Faisabilite ML` journalise la décision, le nombre de lignes, les indicateurs, l'historique maximal, les versions/empreintes de données, la provenance, la configuration, l'empreinte du code d'évaluation et les versions d'exécution. Le rapport JSON est l'artefact. Aucun modèle n'est enregistré.

URI par défaut : backend SQLite local `sqlite:///work/mei-mlflow.sqlite3`, exclu de Git. L'interface locale peut être démarrée avec `scripts/Start-Local.ps1 mlflow`.

## DVC

Le snapshot exporté est ajouté à DVC sous `data/mlops/observations.csv.dvc`. `dvc.yaml` déclare le snapshot, le code du gate, la politique et le lock des dépendances comme dépendances. Le rapport JSON déterministe est une métrique DVC. Le remote local existant est `work/dvc-store`.

L'expérience exécutée utilise le backend SQLite local existant `work/mei-mlflow.sqlite3`, aligné sur le serveur de suivi. Les versions installées pour ce jalon sont MLflow 3.16.1, DVC 3.67.1 et Prefect 3.9.0. `requirements-win-py314.lock` a été régénéré après l'installation afin de figer les dépendances réellement résolues.

La reproduction consiste à restaurer le snapshot avec `dvc pull`, puis lancer `dvc repro ml_feasibility`. Pour obtenir un nouveau snapshot des tables courantes, PostgreSQL doit être disponible et `scripts/Run-ML-Assessment.ps1` réexporte puis versionne la source avant d'exécuter le stage.

