# Intégration des modules

| Composant | Contrat / dépendance | État vérifié |
|---|---|---|
| PostgreSQL | Migrations SQL versionnées, schéma analytique et vue factuelle | Cluster configuré sur 55432 arrêté; aucune lecture intégrée live |
| Pipeline Data Engineering | Prefect, source officielle, contrôles, chargement transactionnel par rôle writer | Code présent; exécution d'ingestion impossible sans PostgreSQL/Docker |
| Observatoire | GET indicators, regions, sectors, observations, timeseries | Contrats API présents; endpoint réel renvoie 503 lorsque la base est absente |
| Comparateur | POST comparisons et comparisons/sensitivity | Code présent; un seul indicateur CNSS ne permet pas de score multicritère interprétable |
| Simulateur | Pydantic et calculs Python déterministes | Tests API/unitaires réussis; benchmark local mesuré |
| Machine Learning | GET /api/ml/status | Répond honnêtement NO_GO_MODEL_TRAINING; aucun endpoint de prédiction |
| Assistant IA | POST /api/assistant/chat, outils fixes, RAG, Ollama facultatif | Testé réellement; utilise un snapshot DVC averti si PostgreSQL est indisponible |
| Streamlit | Navigation vers modules via HTTP backend | Racine et health Streamlit répondent 200; AppTest vérifie la page assistant |

## Erreurs de contrat corrigées

- Le runtime Docker installe désormais les extra dépendances assistant et pipeline nécessaires aux imports des routes.
- Compose publie le port PostgreSQL sur loopback et monte snapshot/index depuis le répertoire de travail.
- L'assistant de secours lit uniquement le snapshot DVC provenant de data.gov.ma et expose l'origine dans la réponse.
- Les rôles PostgreSQL reader/writer sont séparés du rôle de migration.

L'initialisation DVC du snapshot et de l'index reste une étape explicite après le chargement initial. Aucun modèle ML n'est artificiellement exposé.
