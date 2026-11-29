# 09 — Versionnement DVC

`data/raw.dvc` couvre le fichier officiel et son manifeste. `data/processed.dvc` couvre le CSV validé. Les journaux, le staging, l'index HTTP et le cache sont des fichiers de travail. Les binaires gérés par DVC sont exclus de Git. Le stockage `work/dvc-store` a reçu la version qualifiée dans l'environnement local.

```powershell
$env:DVC_SITE_CACHE_DIR = Join-Path (Get-Location).Path 'work/dvc-site-cache'
dvc add data/raw data/processed
dvc push
dvc status -c
dvc pull
```

Exécuter `dvc pull` depuis le dépôt et lui fournir un accès au remote contenant les objets. Le registre des lots relie l'empreinte SHA-256 officielle, la version de traitement et le jeu PostgreSQL. Les empreintes DVC des dossiers identifient leur contenu dans le remote. Une archive de recette contient les fichiers nécessaires à un rejeu local. Un remote durable reste à choisir avant d'automatiser une exécution partagée. Réserver la redistribution aux usages compatibles avec la licence affichée.
