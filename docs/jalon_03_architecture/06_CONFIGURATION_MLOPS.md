# 06 — Configuration MLOps

**DVC.** Dépôt initialisé et stockage local `work/dvc-store` configuré. Dans cette session Windows, définir `DVC_SITE_CACHE_DIR` dans `work` si le cache système est inaccessible. Les zones brutes et préparées sont ignorées et prêtes à être définies comme cibles DVC lorsque leur contenu est qualifié. Conserver une copie durable du remote en dehors d'un dossier de travail éphémère avant la recette de données.

**MLflow.** La recette a créé une exécution technique marquée `smoke-test-synthetique`, métrique `smoke_ok=1` et état `FINISHED`, en accès direct au fichier SQLite associé au serveur. Pour exposer le tracking local, utiliser `scripts/Start-Local.ps1 mlflow`, avec les artefacts dans `work/mlflow-artifacts`. Le serveur HTTP devra être recetté dans un environnement où la boucle locale est disponible.

**Prefect.** Le paquet 3.9.0 est disponible dans l'environnement du cours. Le contrôle a construit un objet flow. Fixer `PREFECT_HOME` dans un dossier de travail propre au projet si nécessaire. La configuration de départ est dans `configs/prefect.md`. Aucun calendrier ou worker n'est nécessaire à ce jalon.
