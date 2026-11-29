# 03 — Organisation du dépôt

| Emplacement | Responsabilité |
|---|---|
| `app/` | Configuration, backend FastAPI et exécuteur de migrations. |
| `frontend/` | Écran Streamlit et lecture du statut HTTP. |
| `infrastructure/migrations/` | SQL PostgreSQL numéroté, avec empreinte à l'application. |
| `configs/` | Choix et paramètres d'orchestration. |
| `scripts/` | Commandes de démarrage local. |
| `tests/` | Tests d'état du backend et de la configuration. |
| `docs/` | Cadrage, audit et architecture. |
| `work/` | Cluster jetable et artefacts ignorés par Git. |

Le dossier de travail initial contenait les livrables des Jalons 1 et 2, aucun dépôt Git et aucune application MEI. Le projet du cours, en dehors de ce dossier, sert uniquement de source d'exécutables MLflow, DVC et Prefect pour la recette. Les futurs dossiers pipelines, ML, RAG et simulation seront introduits avec leurs implémentations.
