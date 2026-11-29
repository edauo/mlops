# 08 — Recette technique du 19 novembre 2026

| Contrôle | Résultat | Preuve |
|---|---|---|
| Imports, compilation, cohérence des dépendances | Réussi | Import app.main, compileall, pip check sans incohérence. |
| Pytest et configuration | Réussi | 3 tests, couvrant le handler FastAPI 200/503 et la configuration sans divulgation du secret. Les sondes de test sont injectées. |
| PostgreSQL | Démarrage observé, connexion bloquée | Cluster 17.10 initialisé. Le serveur a annoncé l'écoute sur 127.0.0.1:55432. Le client psql a reçu WinError 10013. Un test TCP dans un même processus a reproduit 10013. |
| Migrations | SQL vérifié, intégration à tester | PostgreSQL 17 en mode autonome a créé les sept tables dans une transaction de test annulée. La connexion de recette et la réapplication du lanceur restent à vérifier. |
| FastAPI et Streamlit | Commandes exécutées, accessibilité non vérifiée | Les sondes HTTP sur 8003 et 8503 ont échoué. L'état rendu dans le navigateur et la connexion entre les services restent à vérifier. |
| MLflow | Stockage direct vérifié, HTTP non validé | Run technique `FINISHED` dans SQLite. Le premier essai multiprocessus a échoué, et l'essai à un worker n'a pas fourni de preuve HTTP. |
| DVC | Configuration vérifiée | Dépôt reconnu, remote local affiché sous `work/dvc-store`. |
| Prefect | Import et déclaration vérifiés | Création d'un objet flow de contrôle. |
| Ruff | Non exécuté | Binaire et paquet compatibles absents du cache hors ligne. |
| Docker Compose | Non exécuté | Docker absent du PATH. |
| Secrets et données | Vérifié | `.env`, environnement virtuel, cluster et fichiers bruts ignorés par Git. Aucun import économique. |
