# 05 — Environnement et secrets

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Renseigner un mot de passe PostgreSQL dans `.env`. Les variables MEI_ peuvent aussi venir du processus. Le projet lit les valeurs locales via Pydantic Settings, masque le mot de passe dans la représentation et ne transmet pas le secret au frontend. Git ignore `.env`, les environnements virtuels, les zones de travail et les binaires de données.

`pyproject.toml` déclare les noms et versions des dépendances principales et les groupes dev et mlops. Le fichier `requirements-win-py314.lock` fige l'ensemble effectivement installé et vérifié sur cette session Windows. Installer avec `python -m pip install -r requirements-win-py314.lock` pour reproduire cet ensemble. Ruff et les dépendances MLOps optionnelles sont hors de ce fichier. En cas de stratégie hors ligne, fournir un dépôt de roues approuvé et utiliser `--no-index --find-links <dossier>`.
