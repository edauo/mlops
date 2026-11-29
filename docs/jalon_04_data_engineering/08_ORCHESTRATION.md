# 08 — Orchestration Prefect

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-win-py314.lock
pwsh -NoProfile -File scripts/Start-Local.ps1 migrate
pwsh -NoProfile -File scripts/Run-Pipeline.ps1
pwsh -NoProfile -File scripts/Run-Pipeline.ps1 -Offline
```

Lancer ces commandes sur le socle PostgreSQL du Jalon 3. Le flow vérifie la source, acquiert, extrait, standardise et valide avant de charger et relire. Le client HTTP utilise un délai de 15 secondes, deux nouvelles tentatives pour les erreurs réseau temporaires, HTTP 429 ou 5xx, et un délai de trois secondes entre tentatives. Le flow a un plafond de 150 secondes et les commandes PostgreSQL disposent de délais de connexion et de requête. Les exécutions sont manuelles pour cette ressource annuelle historique.

Le serveur Prefect temporaire utilise la boucle locale. Le lanceur configure le chemin de travail, les exemptions localhost et conserve les proxys HTTP(S) applicables. Rejouer sans accès externe avec `-Offline` après une acquisition ou restauration DVC vérifiée.
