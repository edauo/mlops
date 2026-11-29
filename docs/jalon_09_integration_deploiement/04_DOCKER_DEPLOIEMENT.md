# Conteneurisation et déploiement Docker

## Services Compose

- postgres: PostgreSQL 17, volume nommé persistant pgdata, port hôte loopback.
- migrate: rôle admin, attend PostgreSQL healthy, exécute migrations une fois, crée les rôles applicatifs sans droits superuser.
- backend: FastAPI, rôle reader, healthcheck sur /health.
- frontend: Streamlit, réseau Compose vers backend, healthcheck Streamlit.
- pipeline: profil à la demande; Prefect collecte uniquement le dataset Data.gov.ma puis charge PostgreSQL via rôle writer.

Les données et artefacts locaux sont montés depuis data/ et outputs/. Les migrations et le serveur ne sont pas des conteneurs supplémentaires permanents. L'index absent reste signalé comme indisponible.

## Limite de validation

Docker n'est pas installé, donc aucun build ou démarrage Compose réel n'a été possible. La procédure ne constitue pas une preuve de démarrage réussi. Le build nécessite que le snapshot DVC data/mlops/observations.csv soit présent avant Docker build; .dockerignore conserve uniquement ce snapshot et l'inventaire de source nécessaire au pipeline.

Les volumes PostgreSQL ne sont jamais supprimés par le script d'exploitation. Pour un ancien cluster dont le rôle admin n'est pas mei_admin, sauvegarder et adapter les identifiants avant migration; ne pas effacer un volume existant pour résoudre un conflit de rôle.
