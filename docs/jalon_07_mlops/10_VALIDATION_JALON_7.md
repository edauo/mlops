# 10 — Validation du Jalon 7

## Décision

Le Jalon 7 doit se conclure par `NO_GO_MODEL_TRAINING`. Le modèle analytique actuel ne fournit ni série temporelle, ni labels, ni table multivariée croisée. Cette décision évite d'afficher des résultats artificiels.

## Preuves à joindre après exécution

- Profil PostgreSQL réel et décision calculée.
- Identifiant de run Prefect et identifiant MLflow.
- Hash DVC du snapshot et du rapport.
- Résultat de la reproduction du stage avec snapshot restauré.
- Résultat de la suite de tests et de l'endpoint `/api/ml/status`.

## Résultats réellement obtenus

- Profil PostgreSQL : 22 lignes `observed`, 1 indicateur, 12 régions et 10 secteurs indépendants, 1 période par série, 0 ligne non utilisable. Source hôte `data.gov.ma`; empreinte de la ressource brute `96978c6d701c48efdf058c94d3e06fce59fc03fb422a5645036f187a55bee596`.
- Décision : `NO_GO_MODEL_TRAINING`; aucune cible, aucun modèle et aucun score prédictif.
- MLflow : expérience `Beyond Numbers - Jalon 7 - Faisabilite ML`, 4 runs terminés. Dernier run `5a71cfd5271d4d4b86c578966734a108`, décision `NO_GO_MODEL_TRAINING`, modèle `none`.
- DVC : snapshot `data/mlops/observations.csv` versionné; remote `local` synchronisé après push. SHA-256 du snapshot `EA5F2D31218A2B69A7B820ECBC67407FBA5FB7285B818DDE7B3BB40FAE68E920`.
- Reproductibilité : le rapport produit deux fois avec le snapshot identique possède le même SHA-256 `37F9D946CDE89BA8ECC07EEEDCF0AA694E9E41D1C18AF117B669491571368F93`.
- Tests : `34 passed`, 1 avertissement de dépréciation Starlette TestClient/httpx.
- Services vérifiés : API `http://127.0.0.1:8003/health` et `GET /api/ml/status`, Streamlit `http://127.0.0.1:8503/_stcore/health`, serveur MLflow `http://127.0.0.1:5003/health`; réponses HTTP/santé OK.

Le serveur MLflow Windows signale que son backend d'exécution de jobs n'est pas disponible sur cette plateforme. Le suivi d'expériences, le stockage SQLite, la consultation UI et le workflow fonctionnent; aucun job MLflow n'est nécessaire ici, puisqu'aucun modèle ne doit être entraîné.

La télémétrie Prefect et MLflow a été désactivée pour les exécutions locales. Une première exécution exploratoire avait échoué sur un caractère interdit dans le nom Prefect, puis sur le proxy SOCKS; ces causes ont été corrigées avant les runs réussis consignés ci-dessus.

Le Jalon 7 ne valide pas un modèle prédictif. Le passage à un cas ML exige un nouveau jeu audité, fourni par data.gov.ma, puis des critères d'évaluation temporelle ou exploratoire approuvés.
