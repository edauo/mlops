# 07 — Normalisation et pondération

- Maximiser : `100 × (valeur − min) / (max − min)`.
- Minimiser : `100 × (max − valeur) / (max − min)`.
- Un critère constant vaut 50 sur 100 et est identifié comme non discriminant.
- Le poids de calcul vaut `poids saisi / somme des poids positifs`. La contribution vaut `score normalisé × poids de calcul`.
- Le score global est la somme des contributions. Les ex æquo partagent le même rang, avec précision de classement à huit décimales.

La sensibilité modifie chaque poids positif de −20 % et +20 % à tour de rôle, puis normalise de nouveau les poids. Les autres poids saisis restent fixes à chaque scénario. Un rang différent du classement de référence signale une instabilité locale. Les scores dépendent des catégories et critères choisis. Ils n’expriment pas une probabilité de succès.
