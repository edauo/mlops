# Architecture intégrée

## Architecture retenue

Le déploiement local minimal comprend PostgreSQL, un service de migrations à exécution unique, FastAPI et Streamlit. Le pipeline Prefect est lancé à la demande en profil Compose; il n'est pas un serveur permanent. Ollama reste un service local externe facultatif. MLflow, DVC et les artefacts ML ne sont pas requis par le trafic applicatif.

Streamlit → FastAPI → services analytiques et simulateur → PostgreSQL. L'assistant utilise les outils métier, un snapshot DVC officiel et l'index RAG local; il transmet les résultats au LLM configuré uniquement pour la rédaction.

## Dépendances observées

- FastAPI importe les routes Observatoire, Finance, ML et Assistant.
- Les modules Streamlit lisent l'API FastAPI; la page Assistant et la page ML peuvent s'ouvrir sans charger le catalogue PostgreSQL.
- PostgreSQL stocke observations, métadonnées, versions et résultats de qualité.
- Le pipeline collecte une seule ressource validée de data.gov.ma: le classeur CNSS 2022.
- Le ML est au statut NO_GO_MODEL_TRAINING; aucun modèle prédictif n'est déployé.
- Le comparateur dispose d'un seul indicateur; ses résultats sont descriptifs, pas un score multicritère exploitable.

## Ports Compose

Les ports hôte sont publiés sur loopback seulement: PostgreSQL 55432, FastAPI 8003 et Streamlit 8503 par défaut. Les ports internes conteneur sont 5432, 8000 et 8501. Ollama n'est pas publié par Compose; l'URL par défaut du conteneur pointe vers host.docker.internal:11434.

## Disponibilité de l'environnement vérifié

Docker CLI n'est pas installé dans l'environnement courant. Le fichier Compose a été analysé en YAML, mais l'image, les healthchecks de conteneurs et la persistance Docker ne sont donc pas certifiés en exécution.
