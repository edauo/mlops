# Rapport Jalon 12C — validation, stockage et reproductibilité Gold

## Périmètre

Le Jalon 12C consolide le snapshot Gold multidomaine issu du Jalon 12B. Le Gold de référence contenait 365 654 faits ; le registre de certification a examiné 470 107 candidats : 467 817 ont été acceptés, aucun n'a été rejeté et 2 290 sont maintenus en revue. Le snapshot reconstruit contient donc 833 471 faits publiés. Éducation et Immobilier restent sans observation Gold certifiée. Les lignes REVIEW ne sont pas publiées.

Le code Assistant V2 reste préservé. Son benchmark, le RAG, les modèles LLM, le fine-tuning, le multi-agent et l'interface conversationnelle sont reportés. Aucun chargement PostgreSQL partagé, benchmark LLM, actualisation DVC finale des anciens stages ou entraînement de modèle n'est entrepris dans ce jalon.

## Contrat et correction de fréquence

L'audit a révélé une incompatibilité de fréquence dans l'adaptateur de financement : certaines sources BAM trimestrielles avaient été normalisées en mensuel. Le Gold Builder transmet maintenant la fréquence de chaque ligne candidate. Après reconstruction, le calendrier contient 22 périodes annuelles, 450 mensuelles et 201 trimestrielles. Les faits de financement concernés sont désormais répartis en 7 860 mensuels et 4 986 trimestriels. Cette correction modifie la dimension période sans modifier le nombre de faits.

## Validation locale vérifiable

Le dernier rapport de build établit 833 471 faits, 588 indicateurs, 127 sources, 673 périodes, 47 géographies, 54 secteurs et 30 596 catégories. Les contrôles embarqués du builder rapportent zéro doublon de grain, zéro référence orpheline (dimensions et sources), zéro unité manquante et zéro ligne REVIEW publiée. Les faits ont une valeur et une unité renseignées ; cela ne signifie pas que chaque série constitue un panel temporel complet.

Le builder émet `build_provenance.json` avec les empreintes SHA-256 du code builder (`e6ddebf53b12e92af7d0a88463339c5f21cfd6e3e1a4544e7fb3bc4c193f001c`), de l'ensemble des migrations Gold (`42606bfb88eb7850074b82e56251a3bfedf297e24c5c15b939f5dbc3db6b7b95`) et du fichier de dépendances (`eb18f870b2790275e409b1d1d3494ea66a1b06d830cff2c2ffdb246f916d09c5`), avec le SHA-256 de chaque migration, la version Python 3.14.6 et l'empreinte des entrées. Après ajout de la migration nullable, le SHA-256 des faits reste `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24` et celui des clés `155ecd6a9c21cd84831128372f435a0d8d023215c5aab3a6bbfe60e3d885d638`. La copie du fait DVC est binaire-identique.

## PostgreSQL et endpoints

L'accès Docker Engine depuis Work échoue car le moteur Docker Desktop n'est pas actif. Pour éviter de lancer Docker Desktop et d'éventuels redémarrages automatiques de conteneurs existants, une seconde procédure utilise directement PostgreSQL 17 installé localement. `scripts/jalon_12c_local_postgres_validation.ps1` crée un cluster temporaire sous `work/`, avec un port libre, charge le snapshot DVC par `psql`, contrôle les invariants en base et appelle les sept routes Gold FastAPI ainsi que `/health`. Elle arrête et supprime uniquement son cluster temporaire.

Le premier essai local a chargé les 673 périodes puis a révélé un défaut réel de contrat : 22 des 127 ressources n'ont pas de feuille (format non tableur ou feuille non renseignée), alors que `gold.dim_source.sheet_name` était `NOT NULL`. La migration additive `005_gold_optional_source_sheet.sql` autorise désormais SQL `NULL` pour cette métadonnée facultative, sans inventer de valeur ni modifier les faits. Le registre Silver conserve son contrat séparé. La provenance du builder calcule maintenant l'empreinte de l'ensemble des migrations, y compris cette correction.

Le premier chargement natif a réussi sur la machine locale : `COPY` a chargé 673 périodes, 127 sources, 588 indicateurs, 47 géographies, 54 secteurs, 30 596 catégories, 833 471 faits, 683 lignes d'inventaire Silver et 6 exclusions. L'étape Python/FastAPI a ensuite échoué par `AssertionError` au contrôle de `/api/gold/indicators` (ligne 49 du script Python embarqué). L'ancienne assertion ne montrait pas le statut HTTP ni le corps de la réponse; le script a été instrumenté pour les afficher au prochain essai. PostgreSQL a été créé uniquement dans un répertoire temporaire `work/j12c-pg-*`; le `finally` du script l'arrête et le supprime après échec.

La validation API reste donc en attente de diagnostic; les comptes COPY seuls ne prouvent pas le bon fonctionnement des routes. Rejouer depuis PowerShell local non restreint avec le worktree à jour :

```powershell
Set-Location 'C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-integration'
& '.\scripts\jalon_12c_local_postgres_validation.ps1'
```

Le script alternatif `scripts/jalon_12c_isolated_validation.ps1` reste disponible pour Docker local. Le script PostgreSQL natif vérifie `/health`, `/api/gold/domains`, `/api/gold/indicators`, `/api/gold/observations`, `/api/gold/timeseries`, `/api/gold/sources`, `/api/gold/quality` et `/api/gold/compare` après chargement isolé.

## DVC et reconstruction

Le snapshot autonome `data/mlops/gold_snapshot/` conserve une copie du build ainsi que le registre de certification ; `data/mlops/gold_snapshot.dvc` en versionne le contenu sans écraser les livrables de `data/processed/gold/`. Après le nouvel enregistrement de provenance, le pointeur porte toujours 17 fichiers et la somme de répertoire `179edad9d1eb67091c624cf3aa2f1464.dir`; les nouveaux objets ont été poussés au remote local isolé `work/dvc-store-local`. Le statut global DVC historique n'est pas propre : ses stages de faisabilité ML et RAG référencent `data/mlops/observations.csv`, absent du worktree, et les caches Raw/Processed historiques sont indisponibles. Les stages RAG restent reportés.

Reconstruction Gold :

```powershell
Set-Location 'C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-integration'
$python = 'C:\Users\mouad\Documents\ChatGPT\Projet mlops\new-chat\.venv\Scripts\python.exe'
$env:PYTHONPATH = (Join-Path (Get-Location) 'work\python-deps')
& $python -m app.data_pipeline.gold
```

Régénération du snapshot DVC versionné :

```powershell
$dvc = 'C:\Users\mouad\Documents\ChatGPT\Projet mlops\new-chat\.venv\Scripts\dvc.exe'
$env:DVC_SITE_CACHE_DIR = (Join-Path (Get-Location) 'work\dvc-site-cache-local')
& $dvc repro
Copy-Item 'data/processed/gold/build' 'data/mlops/gold_snapshot' -Recurse -Force
Copy-Item 'data/processed/gold/certification_register.csv' 'data/mlops/gold_snapshot/certification_register.csv' -Force
& $dvc add data/mlops/gold_snapshot
& $dvc push data/mlops/gold_snapshot.dvc
```

La reconstruction du pipeline Gold dépend des sources Silver et données de travail présentes dans ce worktree. La copie DVC fige le résultat effectivement certifié ; elle ne rend pas les dépendances Raw absentes récupérables.

## Résultats de tests et empreintes

Les tests spécialisés de construction, environnement, marché et secteur ont été exécutés sur le worktree d'intégration : 16 tests passés, 12 sous-tests passés, 3 avertissements, en 36,34 secondes. Une sélection Gold/API/MLOps a passé 7 tests en 6,08 secondes, avec 1 avertissement Starlette/httpx et 1 test d'état ML désélectionné (son TestClient reste bloqué pendant le démarrage de l'application). Le test de non-régression complet des candidats Gold a ensuite passé séparément : 1 test en 324,35 secondes. Aucun benchmark Assistant n'est inclus.

Le snapshot contient `input_fingerprint.sha256`, `build_provenance.json`, `build_report.json`, `run_report.json` et les dimensions/faits au format CSV. SHA-256 du CSV de faits : `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`. SHA-256 logique des clés de faits : `155ecd6a9c21cd84831128372f435a0d8d023215c5aab3a6bbfe60e3d885d638`.

## Couverture et limites

Les domaines, périodes, sources et séries détaillés sont dans `build_report.json` et le registre de certification. Le volume de faits n'implique pas autant d'observations indépendantes : plusieurs dimensions sont des catégories détaillées, et des séries sont courtes, clairsemées ou non comparables entre bases, fréquences et périmètres. Les indicateurs Gold ne doivent pas être agrégés sans tenir compte de leur nature (stock, flux, taux, indice) et de leurs règles d'additivité.

Les validations du snapshot, DVC et des tests disponibles sont terminées. Le chargement PostgreSQL local a réussi, mais l'appel API `/api/gold/indicators` doit être diagnostiqué à partir du statut et du corps détaillés par le script mis à jour avant de déclarer le contrôle FastAPI achevé.
