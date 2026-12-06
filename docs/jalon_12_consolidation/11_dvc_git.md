# 12.11 — DVC et Git

Les changements de code et de rapports sont versionnés sur `integration/j12-consolidation`. Le dépôt principal reste sur `master`; aucun merge vers `master` n’a été fait.

DVC n’est pas installé dans l’environnement existant et PyPI est indisponible; `dvc status` n’a donc pas pu être exécuté. Aucune référence DVC n’a été actualisée. Les fichiers Raw et sorties volumineuses restent des artefacts locaux ignorés; ils n’ont pas été ajoutés à Git. Aucun dump PostgreSQL, fichier `.env` ou secret n’a été ajouté.

Le commit final d’intégration est créé après les rapports. Vérifier son hash et `git status --short --branch` avant promotion. DVC et la reproductibilité sur un environnement propre restent à valider.
