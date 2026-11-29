# Observabilité

FastAPI ajoute X-Request-ID à chaque réponse et journalise l'identifiant, la méthode, le chemin sans paramètres, le statut HTTP et la durée en millisecondes. Les bodies, prompts, clés et hypothèses financières ne sont pas enregistrés par ce middleware.

Le healthcheck /health vérifie PostgreSQL et renvoie 503 degraded lorsque la base est indisponible. /api/assistant/status expose uniquement fournisseur, modèle, disponibilité du LLM et disponibilité de l'index. /api/ml/status expose la décision de faisabilité et ne prétend pas produire une prédiction.

Le pipeline Prefect journalise l'identifiant de lot, l'état et le compte de lignes; son rapport détaillé conserve les règles de qualité. Compose permet de consulter les logs avec docker compose logs. Les traces d'inférence ne contiennent pas de réponse utilisateur.

Limites: pas de métriques Prometheus, tableau de bord centralisé ni agrégation multi-instance. Les logs restent dans les sorties Docker locales.
