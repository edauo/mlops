# 02 — Choix technologiques

| Domaine | Choix et justification | Charge et compatibilité | Alternative |
|---|---|---|---|
| Langage et modèles de configuration | Python 3.14 et Pydantic Settings | Faible, Python 3.14.6 et imports contrôlés | Variables lues par la bibliothèque standard si la configuration se réduit |
| Base et traitement | PostgreSQL 17, SQL et asyncpg. Pandas réservé au profilage ou à la transformation ultérieure. | Moyenne, moteur et dépendances présents. SQL et Pandas couvrent des usages distincts. | SQLite pour tests isolés uniquement, profilage simple avec CSV natif |
| Backend | FastAPI et Uvicorn, endpoints typés et front découplé | Faible, import contrôlé. | Streamlit seul si le contrat API cesse d'être une exigence |
| Interface | Streamlit pour une première interface légère | Faible, paquet installé. | Interface HTML minimale si l'objectif de prototypage change |
| ML | Scikit-learn pour des baselines et Statsmodels pour des séries si le jeu est qualifié | Différé, compatibilité Statsmodels non vérifiée. | Baseline déterministe et calcul de métriques explicites |
| Traçabilité | DVC pour les fichiers bruts, MLflow pour les expériences | Moyenne, DVC et stockage local MLflow contrôlés. | Manifeste d'empreintes pour les premiers contrôles |
| Orchestration | Prefect 3 prévu pour des flows Python et un démarrage local | Faible pour le prototypage. Airflow ajoute la configuration d'un déploiement séparé. | Commande locale tant que seule une exécution manuelle est nécessaire |
| Déploiement | Docker Compose et démarrage Windows natif | Moyenne. Docker absent de cette session. | PostgreSQL natif et processus Python séparés |
| Qualité | Pytest et Ruff | Faible. Pytest vérifié. Ruff déclaré, paquet indisponible hors ligne. | Compilation Python comme contrôle de syntaxe |

Références : [Prefect · déploiements](https://docs.prefect.io/v3/concepts/deployments) · [Docker · ordre de démarrage](https://docs.docker.com/compose/how-tos/startup-order/).
