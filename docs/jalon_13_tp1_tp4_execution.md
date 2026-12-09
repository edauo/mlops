# Beyond Numbers — Exécution TP1 à TP4

Date de vérification : 9 décembre 2026  
Branche : `feature/mlops-infrastructure`  
Entraînement effectué pour ce livrable : non

## TP1 — Boîte à outils MLOps

- Environnement Python verrouillé : Python 3.14.6, MLflow 3.16.1, DVC 3.67.1 et Prefect 3.9.0.
- Git fournit l'identité du code; DVC la référence des données; MLflow conserve runs, paramètres et artefacts.
- Base MLflow isolée dans `work/mlops/mlflow/mlflow.db`; site-cache DVC et artefacts sous `work/mlops/`.
- Une vérification exécutée a journalisé le manifeste Gold et l'état de la chaîne d'outils dans l'expérience MLflow `beyond-numbers/mlops/tp1-tp4/toolchain-audit`, run `fcc9b70d48eb4fbea54ef0ca4eb75633`.

## TP2 — Pipeline MLOps simple

Le stage DVC `tp1_tp4_gold_ledger` exécute `scripts/ml_campaign/write_tp1_tp4_gold_ledger.py`. Il vérifie les fichiers requis du snapshot, recalcule le nombre de faits dans le CSV, compare le total au rapport Gold puis écrit un manifeste déterministe. Il ne lit pas PostgreSQL et n'entraîne aucun modèle.

Résultat : **833 471 lignes de faits vérifiées**; aucun écart avec le rapport de construction Gold. `dvc status dvc.yaml:tp1_tp4_gold_ledger` a renvoyé `Data and pipelines are up to date.`

## TP3 — Artefacts et registre MLflow

Le run de registre `06cb22ec52fc4c5a8999cbed1e6ffcaf` a publié un modèle baseline déterministe, nommé `BeyondNumbersInflationNaiveBaseline`, version 1, sous l'alias MLflow `candidate`. Le modèle répète la dernière valeur fournie; il ne comporte aucun ajustement ni entraînement. Son entrée et sa sortie sont décrites par une signature MLflow, et l'exemple d'entrée provient de l'historique IPC dérivé du Gold.

Le chargement par alias a été testé : la prédiction à un pas `4.9955396967` correspond à la dernière valeur d'entrée. Les performances déjà mesurées pour cette baseline sur le test chronologique sont MAE `0.5002` et RMSE `0.6399`. Le modèle n'est **pas** promu en production; aucun alias `champion` ou `production` ne lui a été attribué.

## TP4 — Versionnement DVC des données et de l'expérience

- Snapshot Gold : DVC `179edad9d1eb67091c624cf3aa2f1464.dir`, 17 fichiers, 909 260 165 octets; SHA-256 Gold `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`.
- Le registre de certification et le CSV des faits sont présents dans le snapshot; le nombre de lignes a été recompté.
- Le ledger TP1–TP4 est une sortie DVC; son cache a été poussé vers `transfer` et vérifié synchronisé.
- Expérience DVC créée : `tp4-gold-version-ledger`. Elle ne déclenche aucun des anciens stages de faisabilité ou d'assistant.

## Commandes de reproduction

Depuis `work-mlops` dans PowerShell :

```powershell
. .\work\mlops\activate_ml_environment.ps1
..\new-chat\.venv\Scripts\dvc.exe exp run --single-item --force --name tp4-gold-version-ledger tp1_tp4_gold_ledger
..\new-chat\.venv\Scripts\dvc.exe status dvc.yaml:tp1_tp4_gold_ledger
..\new-chat\.venv\Scripts\dvc.exe push --remote transfer reports\mlops\tp1_tp4_gold_ledger.json
.\.venv\Scripts\python.exe scripts\ml_campaign\log_tp1_tp4_demo.py
.\.venv\Scripts\python.exe scripts\ml_campaign\register_tp3_baseline.py
```

Les runs et le registre MLflow restent dans la base locale de ce worktree. Aucun fichier `.env`, secret, base PostgreSQL ou environnement virtuel n'est inclus dans les artefacts DVC.
