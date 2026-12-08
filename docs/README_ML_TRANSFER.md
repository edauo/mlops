# Package de transfert Beyond Numbers ML

**Parcours actif mis à jour :** machine 2 indisponible; les sept chantiers sont regroupés sur machine 1. Pour préparer l'environnement local et les sept worktrees, exécuter `work-mlops/scripts/setup_machine1_ml.ps1`. Les instructions ci-dessous de transfert vers machine 2 sont archivées et ne font plus partie du parcours actif.

Le dossier transféré contient un bundle Git autonome, le Gold certifié, les objets du remote DVC local et les dépendances épinglées. Le remote a été reconstruit à partir des 17 fichiers du snapshot, puis son hash de répertoire a été comparé au pointeur versionné `179edad9d1eb67091c624cf3aa2f1464.dir`. Le SHA-256 du fichier de faits doit être `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`.

## Installation machine 2 (Windows)

1. Copier/extrair tout `Beyond-Numbers-ML-Transfer` vers un dossier local de la machine 2. Ne pas séparer les sous-dossiers.
2. Ouvrir PowerShell dans le dossier extrait et vérifier le manifeste et le bundle :

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\verify_ml_transfer.ps1
```

3. Installer Python 3.14 x64 et Git s'ils ne sont pas présents. Puis exécuter l'installation (l'installation Python récupère les distributions épinglées depuis l'index configuré; prévoir l'accès réseau Internet ou un index miroir, sans connexion machine-à-machine) :

```powershell
.\scripts\install_beyond_numbers_ml.ps1 -InstallRoot "$env:USERPROFILE\Beyond-Numbers-ML"
```

4. Créer les quatre worktrees machine 2 et restaurer le Gold DVC dans chacun :

```powershell
.\scripts\create_machine2_worktrees.ps1 -InstallRoot "$env:USERPROFILE\Beyond-Numbers-ML"
```

5. Vérifier que les quatre worktrees ont la branche attendue, le commit de référence identique, aucun changement Git inattendu et que `dvc status data/mlops/gold_snapshot.dvc` est propre. Comparer le SHA-256 `fact_observation.csv`. Ne pas démarrer un entraînement si l'un de ces contrôles échoue.

Le chemin d'installation est défini par `-InstallRoot`; aucun script ne contient le chemin absolu de la machine de préparation. La limite de charge de départ est de trois entraînements simultanés sur machine 2, à réduire selon RAM/VRAM mesurées.

## Retour vers machine 1

Depuis PowerShell sur machine 2, exporter branches, rapports, modèles, datasets de mission et artefacts MLflow sans inclure le Gold, les caches DVC, environnements, `.env` ou bases PostgreSQL :

```powershell
.\scripts\export_machine2_results.ps1 -InstallRoot "$env:USERPROFILE\Beyond-Numbers-ML"
```

Copier le dossier `Beyond-Numbers-ML-Return` vers machine 1, puis vérifier ses empreintes et son bundle :

```powershell
.\verify_machine2_return.ps1 -ReturnRoot 'D:\Beyond-Numbers-ML-Return'
```

Fetcher les branches depuis le bundle dans le dépôt commun; intégrer chaque branche par revue et tests isolés. Les artefacts MLflow sont exportés dossier par dossier; importer les runs/artefacts dans un nouveau store ou les conserver séparés. Ne jamais fusionner les fichiers SQLite MLflow.

## Contenu exclu

Aucun `.env`, secret, clé API, dump PostgreSQL, environnement virtuel, cache d'entraînement, rapport d'audit volumineux ni données brutes non Gold n'est inclus.
