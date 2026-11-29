# 07 — Automatisation

Le flow Prefect `Beyond Numbers — Gate ML & MLOps` enchaîne la lecture du snapshot, les contrôles de source et de qualité, la décision de faisabilité, la production du rapport et l'enregistrement MLflow.

Le script PowerShell exporte le snapshot depuis PostgreSQL, le versionne via DVC, exécute le stage, pousse les objets dans le remote DVC local et vérifie ce remote. Une défaillance de source ou de qualité fait échouer le run. Un résultat `NO_GO_MODEL_TRAINING` est un succès du workflow mais ne déclenche aucune promotion.

