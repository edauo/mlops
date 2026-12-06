# 12.9 — PostgreSQL et FastAPI

Ce jalon n’a pas été exécuté sur une base. `docker info` a échoué avec `permission denied` sur le moteur Docker Desktop; le port PostgreSQL `127.0.0.1:55432` ne répond pas et l’API `127.0.0.1:8003` n’est pas démarrée.

Aucun volume Docker n’a été modifié, aucune migration n’a été appliquée, aucune sauvegarde n’a été nécessaire et aucune donnée n’a été chargée. Les tests unitaires Gold/API (5) ont passé, mais ils ne constituent pas une validation PostgreSQL ni un test HTTP contre le service réel.

À reprendre dans un environnement autorisé : démarrer un PostgreSQL isolé, vérifier la configuration et les migrations, sauvegarder avant toute base partagée, charger le Gold transactionnellement, comparer les lignes certifiées, puis exercer les neuf routes Gold et Assistant listées dans le cahier de jalon.
