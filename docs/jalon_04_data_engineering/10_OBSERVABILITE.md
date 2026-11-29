# 10 — Observabilité

Chaque exécution obtient un UUID et un rapport dans `data/pipeline-reports/`. Les métadonnées comprennent début, fin, durée, source, SHA-256, version du traitement, statut, nombre de fichiers, lignes extraites, validées, rejetées, chargées, ainsi que le résultat de chaque règle. Les rapports SQL sont accessibles dans `pipeline_run` et `data_quality_result`. Les heures du registre sont en UTC.

Un échec indique la phase et la classe de l'exception. La connexion PostgreSQL utilise la configuration du Jalon 3. Les secrets de connexion ne sont inclus ni dans le rapport ni dans les paramètres du flow. Après vérification locale, le journal Prefect indique l'ordre et le résultat des tâches.

```sql
SELECT id, status, rows_extracted, rows_validated, rows_loaded, error_code
FROM pipeline_run ORDER BY started_at DESC;
```
