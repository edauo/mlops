# 05 — API et interface

## API FastAPI

Les contrats Pydantic sont dans `app/finance.py` et le routeur est inclus par `app/main.py`.

| Méthode et route | Fonction |
|---|---|
| `POST /api/finance/validate` | Valide les hypothèses et renvoie des avertissements métier |
| `POST /api/finance/simulate` | Calcule les trois scénarios |
| `POST /api/finance/scenarios` | Alias explicite de comparaison des scénarios |
| `POST /api/finance/sensitivity?perturbation_pct=10` | Calcule les impacts un facteur à la fois |

## Interface

La navigation Streamlit conserve Accueil, Observatoire, Comparateur et Sources. La nouvelle page Simulateur financier permet de saisir les paramètres, configurer les multiplicateurs, comparer les sorties, lire la courbe de trésorerie centrale et consulter la sensibilité.

Les résultats signalent leur nature d'hypothèses utilisateur. L'interface rappelle que les scénarios ne sont pas des prévisions et affiche les limites fiscales et de calendrier d'encaissement.

