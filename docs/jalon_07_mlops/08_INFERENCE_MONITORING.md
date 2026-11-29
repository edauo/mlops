# 08 — Inférence et monitoring

Aucun service d'inférence n'est exposé et aucune route ne renvoie de prévision. `GET /api/ml/status` affiche le statut issu du rapport de faisabilité, ainsi que les dimensions du jeu et la recommandation. L'interface MLflow locale est accessible sur `http://127.0.0.1:5003`.

La page Streamlit Machine Learning présente cet état expérimental. Elle ne trace pas de drift ou de performance dans le temps : il n'existe ni modèle déployé ni nouvelles observations de référence. Le prochain audit devra comparer des versions compatibles du dataset et mesurer la qualité d'entrée avant toute expérimentation.

