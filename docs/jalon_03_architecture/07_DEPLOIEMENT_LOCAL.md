# 07 — Déploiement local

## Option Compose

Depuis la racine, créer `.env` depuis l'exemple et renseigner le mot de passe PostgreSQL avant de lancer `docker compose up --build`. Compose démarre PostgreSQL, attend son healthcheck, applique la migration puis lance le backend et l'interface. Le port PostgreSQL reste interne. Les deux ports applicatifs sont publiés sur la boucle locale et redéfinissables.

## Option Windows

Utiliser une instance de développement PostgreSQL à l'adresse et au port configurés. Créer, via le rôle d'administration, le rôle de connexion et la base MEI, puis aligner les valeurs de `.env`. Le rôle de migration doit pouvoir créer les objets dans la base. Restreindre l'instance locale et utiliser l'authentification SCRAM. Une installation Docker éventuelle constitue une alternative au cluster Windows.

Après installation des dépendances, exécuter depuis la racine :

```powershell
pwsh -NoProfile -File scripts/Start-Local.ps1 migrate
pwsh -NoProfile -File scripts/Start-Local.ps1 backend
pwsh -NoProfile -File scripts/Start-Local.ps1 frontend
pwsh -NoProfile -File scripts/Start-Local.ps1 mlflow
```

Laisser chaque service long dans un terminal distinct. Installer le groupe `mlops` si nécessaire pour le dernier service.

| Service | URL ou adresse prévue |
|---|---|
| FastAPI | http://127.0.0.1:8003/health |
| Streamlit | http://127.0.0.1:8503 |
| MLflow optionnel | http://127.0.0.1:5003 |
| PostgreSQL local | 127.0.0.1:55432 |

Vérifier `/health` en HTTP 200 avec base disponible et 503 avec base indisponible. Vérifier aussi `/_stcore/health`, puis ouvrir l'interface et contrôler le statut du backend ainsi que l'absence de chiffres économiques. `MEI_BACKEND_URL` doit suivre le port backend utilisé en mode natif.
