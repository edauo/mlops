# Tests

## Tests ajoutés

tests/test_assistant.py couvre:

- classification des intentions principales;
- création d'un corpus uniquement à partir d'une ressource officielle;
- rejet des liens externes au domaine autorisé;
- indexation et récupération lexicale locale;
- rejet d'une affirmation numérique non soutenue;
- appel du simulateur financier déterministe avec des hypothèses explicitement typées;
- statut ML via le contrat API.

## Commandes

    .venv/Scripts/python.exe -m pytest tests/test_assistant.py -q
    .venv/Scripts/python.exe -m pytest -q

La première exécution ciblée a donné **7 tests réussis**. L'avertissement de dépréciation du TestClient Starlette/httpx est préexistant à la logique métier et ne bloque pas les tests.

La dernière suite complète après intégration a donné **41 tests réussis et 2 ignorés**. Un contrôle Ruff a été tenté mais le module Ruff n'est pas installé dans cet environnement; aucun paquet n'a été installé pour contourner cette absence.

## Couverture restante

La conversation réelle avec Ollama, la consultation PostgreSQL en direct, le rendu Streamlit navigateur et le test de charge sont des validations d'intégration à effectuer avec les services démarrés. Les fixtures de tests ne sont jamais mélangées au snapshot ni à l'index.
