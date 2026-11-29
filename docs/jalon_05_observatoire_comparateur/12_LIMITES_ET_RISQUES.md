# 12 — Limites et risques

| Limite | Effet |
|---|---|
| Un indicateur et un millésime qualifiés | Scores multicritères, sensibilité et variations historiques sans résultat réel à ce stade. |
| Deux ventilations indépendantes | Aucun croisement secteur × région. |
| Classification sectorielle propre au tableau | Toute correspondance avec un autre référentiel exige une preuve. |
| Effacement des catégories non couvertes dans une nouvelle version | Les comparaisons signalent l’absence. Le calcul ne substitue pas une autre version. |
| Accès aux services locaux requis | PostgreSQL doit être alimenté avant l’ouverture de l’interface. FastAPI et Streamlit restent sur la boucle locale. |

L’ajout d’indicateurs et de périodes nécessite un audit de compatibilité. Les services de calcul ont des tests synthétiques isolés pour anticiper cette extension.
