# 07 — Validation du Jalon 6

## Conditions de validation

- Les routes de validation, de simulation, de comparaison et de sensibilité répondent avec des contrats Pydantic.
- Les calculs sont reproductibles et séparent résultat opérationnel, intérêts, principal remboursé et trésorerie.
- Une marge unitaire nulle ou négative ne produit pas de seuil de rentabilité fini.
- Les scénarios sont éditables, déterministes et explicitement présentés comme hypothèses.
- L'interface comporte les entrées, résultats, courbe de trésorerie, comparaison, sensibilité, formules et limites.
- Les tests unitaires, API et Streamlit passent.
- Les services sont démarrés et leurs URL de santé sont vérifiées.
- Les données économiques externes continuent de provenir exclusivement de data.gov.ma. Les données synthétiques restent confinées aux tests.

## Exécution effectuée

- Suite complète : `29 passed` avec PostgreSQL de recette activé.
- Tests ciblés du modèle, des API et du parcours Streamlit : `9 passed`.
- Un avertissement de dépréciation provient de Starlette TestClient avec `httpx`; il ne fait pas échouer les tests.
- API locale : `http://127.0.0.1:8003/health` répond `status=ok`, `database=ok`.
- Interface locale : `http://127.0.0.1:8503/_stcore/health` répond `ok`.
- Contrôle API réel : validation acceptée, trois scénarios renvoyés, sensibilité de neuf paramètres renvoyée.
- Jeu de contrôle saisi dans l'API : scénario central à 36 000 MAD de résultat avant impôt et 36 000 MAD de trésorerie finale sur 12 mois.

## Réserves

Les données CNSS du catalogue restent uniquement descriptives et ne participent pas à la simulation. Le modèle demeure simplifié : fiscalité, TVA, amortissements, retards de paiement, saisonnalité et inflation ne sont pas simulés. L'avertissement de dépréciation concerne uniquement la pile de test HTTP.

