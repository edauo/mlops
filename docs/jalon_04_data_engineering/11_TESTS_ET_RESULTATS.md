# 11 — Tests et résultats observés

Recette du 19 novembre 2026. Les durées mesurent le traitement du lot, après le démarrage du serveur temporaire Prefect.

| Lot | Acquisition | Résultat | Extraites / validées / rejetées / ajoutées | Durée |
|---|---|---|---|---:|
| `e5d1b2dc-91bc-4d3f-ac23-3dbefd672299` | Téléchargement HTTPS officiel | PASS | 22 / 22 / 0 / 22 | 6,558 s |
| `6fa114f0-829c-45f6-83d1-bf51956cdfa1` | Requête conditionnelle, contenu identique sauvegardé une seule fois | PASS | 22 / 22 / 0 / 0 | 5,734 s |
| `0b9e6864-4a99-4220-9b70-d2c851299540` | Rejeu sur le cache officiel avec contrôle du SHA-256 | PASS | 22 / 22 / 0 / 0 | 0,181 s |

Les trois lots réutilisent la version PostgreSQL 1 et relisent les 22 faits. Le rapprochement donne 316 038 pour chacun des deux tableaux. Les totaux ne sont pas stockés en tant que faits. Les deux ventilations par région et par secteur représentent le même ensemble. L'archive contient les trois rapports JSON, les données et les pointeurs DVC.

| Vérification | Résultat |
|---|---|
| `MEI_TEST_POSTGRES=1`, `python -m pytest -q` | 12 tests réussis, dont fichier corrompu, valeurs absentes, provenance, doublons, rollback et rejeu dans un schéma temporaire synthétique isolé. |
| `python -m app.migrate` | Nouvelle migration appliquée. Rejeu sans modification de l'historique. |
| `dvc add`, `dvc push`, `dvc status -c` | Cinq objets poussés, cache et remote en phase. |
| `python -m pip check` | Cohérence des dépendances vérifiée. FastAPI figé à 0.143.1, compatible avec Prefect 3.9.0. |
| FastAPI `http://127.0.0.1:8003/health` | HTTP 200, `database: ok`. |
| Streamlit `http://127.0.0.1:8503/_stcore/health` | HTTP 200. `AppTest` a vérifié le rendu de la démonstration, le total et le scénario de trésorerie. |

Le premier essai Prefect s'est interrompu avant la création d'un lot à cause d'une dépendance SOCKS. Le lanceur a conservé le proxy HTTPS et adapté l'environnement du serveur local. Les trois essais ci-dessus sont les exécutions métier observées après correction.
