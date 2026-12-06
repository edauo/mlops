# 12.8 — Environnement de tests

Python 3.14.6; `pytest 9.1.1`, `pydantic-settings 2.15.0`, `fastapi 0.143.1`, `streamlit 1.67.0`, `openpyxl 3.1.5`, `joblib 1.6.0` et `scikit-learn 1.9.1` ont été lus dans l’environnement existant de `new-chat`.

Une `.venv` neuve a été créée dans le worktree d’intégration. L’installation depuis `pyproject.toml` n’a pas pu joindre PyPI, avec erreur DNS `pypi.org`. La branche Environment déclare `xlrd==2.0.2` et le lock le référence, mais ce paquet n’est présent dans aucun environnement local inspecté.

| Suite | Résultat observé |
|---|---|
| `tests/test_market_parsers.py` | 3 réussis |
| `tests/test_gold_model.py` + `tests/test_gold_api.py` | 5 réussis |
| `tests/test_assistant.py` | 6 premiers tests réussis; suite interrompue pendant un test de réponse |
| `tests/test_construction_parser.py` | Bloqué à la collecte : `xlrd` absent |
| `tests/test_sector_parsers.py` | Non exécuté; même dépendance importée par le parseur |
| `tests/test_environment_parsers.py` | Bloqué à la collecte : `xlrd` absent |
| Suite complète | Non exécutée; dépendance manquante et réponse Assistant restée bloquée |

La commande directe documentée `python scripts/run_market_parsers.py` échoue à résoudre `app` dans cet environnement. L’invocation en module `python -m scripts.run_market_parsers` a fonctionné.
