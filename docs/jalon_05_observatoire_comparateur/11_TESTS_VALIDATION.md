# 11 — Tests et résultats

Recette du 19 novembre 2026. Les observations réelles sont celles du classeur officiel CNSS 2022 qualifié au Jalon 4, version PostgreSQL 1.

| Contrôle | Résultat observé |
|---|---|
| Pytest avec `MEI_TEST_POSTGRES=1` | 20 tests réussis, dont validation des paramètres, calculs, valeurs absentes, traçabilité et lecture des huit routes FastAPI. Une alerte de dépréciation Starlette sur son client de test reste ouverte. |
| PostgreSQL et API | 12 régions, 10 secteurs, 316 038 dans chaque découpage. Le filtre de catégories et la pagination renvoient le sous-ensemble attendu. Une période absente retourne une liste vide. |
| Provenance publique | La fiche du catalogue et le lien vers le classeur data.gov.ma ont répondu HTTP 200. Le classeur répond avec la signature ZIP attendue d’un XLSX. |
| Parcours Streamlit | Accueil, observatoire régional et sectoriel, filtre régional, comparaison descriptive des deux ventilations et page des sources vérifiés avec AppTest. Le graphique régional a également été vérifié dans le navigateur. |
| Pondération et sensibilité | Sur fixture isolée, deux scores égaux partagent le rang 1. Modifier le poids de 50 à 100 produit 66,66666667 contre 33,33333333. Le diagnostic de changement de rang est reproductible. |
| Calcul temporel | Tests avec base nulle, valeur négative, périodes manquantes et CAGR valide. En données réelles, une seule année déclenche l’état indisponible. |
| Socle existant | FastAPI et Streamlit répondent localement. La démonstration historique est toujours exécutable et ses valeurs de seuil et de trésorerie ont été vérifiées séparément. |
| Pipeline J4 | Lot `5fd49e60-9a77-4d07-b0fd-a93df9b9e3fa` rejoué hors ligne, PASS, 22 observations contrôlées, aucune insertion. |

Pour rejouer les tests, démarrer PostgreSQL, appliquer `python -m app.migrate`, disposer des faits CNSS en base puis lancer `python -m pytest -q` avec `MEI_TEST_POSTGRES=1` dans PowerShell. Les tests synthétiques n’alimentent pas les données affichées.
