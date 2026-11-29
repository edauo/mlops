# 07 — Chargement PostgreSQL

Appliquer la migration avec `python -m app.migrate`. Les versions sont identifiées par le triplet ressource, SHA-256 et version de transformation. Un verrou transactionnel sérialise les chargements du projet. Les références, la version, les observations, les contrôles et le bilan sont validés atomiquement. Toute exception avant commit annule les insertions du chargement. Un FAIL peut ensuite être enregistré séparément. Le rapport local reste disponible si PostgreSQL est inaccessible.

Un fichier corrigé crée une autre version et préserve l'historique. Un rejeu d'une version existante compare les valeurs et les cellules et ajoute uniquement une entrée de journal. Une ligne manquante ou modifiée dans une version existante bloque le rejeu. Les rapports distinguent lignes ajoutées et observations revérifiées.

```sql
SELECT region_code IS NOT NULL AS ventilation_regionale, count(*) AS lignes, sum(value) AS effectif
FROM fact_economic_indicator
WHERE dataset_version_id = 1
GROUP BY 1;
```

Les deux sommes représentent le même total sous deux découpages. Elles se lisent séparément.
