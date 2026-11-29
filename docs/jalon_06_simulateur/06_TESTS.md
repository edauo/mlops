# 06 — Tests

`tests/test_finance.py` couvre les formules, le seuil absent en cas de marge nulle ou négative, le manque de financement, le prêt amortissable, la répétabilité des scénarios, la validation des valeurs et les routes API.

`tests/test_finance_ui.py` exécute le parcours Streamlit avec des réponses API synthétiques isolées. Ces fixtures servent uniquement à tester l'interface et ne sont jamais chargées comme données économiques.

L'exécution réelle PostgreSQL existante couvre le catalogue CNSS dans `tests/test_observatory.py`. Le simulateur ne lit pas ces observations pour calculer une rentabilité.

