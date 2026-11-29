# 08 — API FastAPI

| Méthode et route | Contrat |
|---|---|
| GET `/api/indicators` | Catalogue par indicateur, version, fréquence et ventilation. |
| GET `/api/indicators/{code}` | Entrées de catalogue, ou 404 si inconnu. |
| GET `/api/regions` | Codes et libellés régionaux couverts. |
| GET `/api/sectors` | Codes et libellés sectoriels couverts. |
| GET `/api/observations` | `indicator`, `dimension`, `period`, `grain`, `entity` répété, `limit`, `offset`. Réponse `items`, `offset`, `limit`, `has_more`. |
| GET `/api/timeseries` | `indicator`, `dimension`, `entity` et `grain`. Retourne les points, les lacunes, la compatibilité et les métriques disponibles. |
| POST `/api/comparisons` | `dimension`, `period`, `grain`, `entities`, `criteria` avec `indicator`, `weight`, `direction`. Détails traçables et rangs si calculables. |
| POST `/api/comparisons/sensitivity` | Même requête. Renvoie le résultat de référence, les scénarios et le diagnostic de stabilité. |

Valeurs autorisées pour `dimension` : `region`, `sector`. `grain` vaut `year`, `quarter` ou `month`. Les périodes utilisent ISO `AAAA-MM-JJ`. `direction` vaut `max` ou `min`. Les filtres sont paramétrés. Les entrées invalides renvoient 422, les indisponibilités de connexion renvoient 503. Le contrat interactif est consultable dans [OpenAPI](http://127.0.0.1:8003/docs).
