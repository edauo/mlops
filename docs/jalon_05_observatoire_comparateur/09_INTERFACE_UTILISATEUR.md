# 09 — Interface et lancement local

L’Accueil présente la couverture. L’Observatoire fournit les filtres, les valeurs et leurs sources. Le Comparateur propose les valeurs descriptives, puis les poids, sens et rangs si la période contient les critères nécessaires. Sources et méthodologie expose les identifiants et les règles. Les messages distinguent vide, indisponibilité et couverture insuffisante.

```powershell
postgres -D work/j3_pg -h 127.0.0.1 -p 55432
pwsh -NoProfile -File scripts/Start-Local.ps1 backend
pwsh -NoProfile -File scripts/Start-Local.ps1 frontend
```

Les commandes de lancement utilisent trois processus. Le socle nécessite PostgreSQL et les migrations J3–J4, puis le chargement CNSS. [Interface locale](http://127.0.0.1:8503) · [Santé FastAPI](http://127.0.0.1:8003/health)

La démonstration historique reste disponible séparément. Depuis la racine, fixer `PYTHONPATH` au dossier courant et exécuter `python -m streamlit run frontend/demo.py --server.port 8504`.
