[CmdletBinding()]
param(
    [string]$InstallRoot = (Join-Path $env:USERPROFILE 'Beyond-Numbers-ML'),
    [string]$PythonLauncher = 'py'
)
$ErrorActionPreference = 'Stop'
$packageRoot = Split-Path -Parent $PSScriptRoot
$repoPath = Join-Path $InstallRoot 'repo'
$venvPath = Join-Path $InstallRoot '.venv'
$dvcRemote = Join-Path $packageRoot 'dvc-remote'

if (-not (Test-Path (Join-Path $packageRoot 'git.bundle'))) { throw 'git.bundle absent du dossier de transfert.' }
if (-not (Test-Path (Join-Path $packageRoot 'dvc-remote\files\md5'))) { throw 'Objets DVC absents du dossier de transfert.' }
if (Test-Path $repoPath) { throw "Le dépôt cible existe déjà : $repoPath. Choisir un InstallRoot vide." }
New-Item -ItemType Directory -Path $InstallRoot -Force | Out-Null
git clone (Join-Path $packageRoot 'git.bundle') $repoPath
if ($LASTEXITCODE -ne 0) { throw 'Échec du clone depuis le bundle.' }
git -C $repoPath config core.longpaths true
git -C $repoPath checkout -B integration/j12-consolidation origin/integration/j12-consolidation
if ($LASTEXITCODE -ne 0) { throw 'Impossible de sélectionner le commit commun de campagne.' }

& $PythonLauncher -3.14 -m venv $venvPath
if ($LASTEXITCODE -ne 0) { throw 'Python 3.14 est requis. Installer Python 3.14 x64 et réessayer.' }
$python = Join-Path $venvPath 'Scripts\python.exe'
& $python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw 'Mise à niveau pip échouée.' }
& $python -m pip install -r (Join-Path $repoPath 'requirements-ml-campaign.txt')
if ($LASTEXITCODE -ne 0) { throw 'Installation des dépendances ML échouée.' }

New-Item -ItemType Directory -Path $dvcRemote -Force | Out-Null
$dvc = Join-Path $venvPath 'Scripts\dvc.exe'
Push-Location $repoPath
try {
    & $dvc remote add --local transfer $dvcRemote
    if ($LASTEXITCODE -ne 0) { throw 'Configuration du remote DVC de transfert échouée.' }
    & $dvc cache dir (Join-Path $InstallRoot 'cache\base') --local
    if ($LASTEXITCODE -ne 0) { throw 'Configuration du cache DVC échouée.' }
    & $dvc pull -r transfer data/mlops/gold_snapshot.dvc
    if ($LASTEXITCODE -ne 0) { throw 'Restauration du Gold certifié depuis le remote DVC échouée.' }
    & $dvc status data/mlops/gold_snapshot.dvc
    if ($LASTEXITCODE -ne 0) { throw 'Contrôle du snapshot DVC échoué.' }
} finally { Pop-Location }

Write-Host "Installation de base validée : $InstallRoot"
Write-Host "Python partagé : $python"
Write-Host 'Étape suivante : exécuter scripts/create_machine2_worktrees.ps1 depuis le dossier de transfert.'
