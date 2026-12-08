[CmdletBinding()]
param([string]$InstallRoot = (Join-Path $env:USERPROFILE 'Beyond-Numbers-ML'))
$ErrorActionPreference = 'Stop'
$packageRoot = Split-Path -Parent $PSScriptRoot
$repoPath = Join-Path $InstallRoot 'repo'
$dvcRemote = Join-Path $packageRoot 'dvc-remote'
$dvc = Join-Path $InstallRoot '.venv\Scripts\dvc.exe'
if (-not (Test-Path $repoPath)) { throw 'Dépôt non installé. Exécuter install_beyond_numbers_ml.ps1.' }
if (-not (Test-Path $dvc)) { throw 'DVC absent de l environnement campagne.' }
$tasks = @(
    @{ Branch = 'feature/ml-inflation'; Name = 'work-ml-inflation' },
    @{ Branch = 'feature/ml-unemployment'; Name = 'work-ml-unemployment' },
    @{ Branch = 'feature/ml-credit'; Name = 'work-ml-credit' },
    @{ Branch = 'feature/ml-anomalies'; Name = 'work-ml-anomalies' }
)
$baseCommit = (git -C $repoPath rev-parse refs/heads/integration/j12-consolidation).Trim()
if ($LASTEXITCODE -ne 0) { throw 'Branche de référence integration/j12-consolidation absente.' }
foreach ($task in $tasks) {
    $path = Join-Path $InstallRoot $task.Name
    if (Test-Path $path) { throw "Worktree cible existe déjà : $path" }
    $branchExists = git -C $repoPath show-ref --verify --quiet "refs/heads/$($task.Branch)"
    if ($LASTEXITCODE -eq 0) {
        git -C $repoPath worktree add $path $task.Branch
    } else {
        git -C $repoPath worktree add $path -b $task.Branch $baseCommit
    }
    if ($LASTEXITCODE -ne 0) { throw "Création échouée : $($task.Branch)" }
    New-Item -ItemType Directory -Path (Join-Path $path "work\$($task.Name)\mlflow") -Force | Out-Null
    New-Item -ItemType Directory -Path (Join-Path $path "work\$($task.Name)\artifacts") -Force | Out-Null
    Push-Location $path
    try {
        & $dvc remote add --local transfer $dvcRemote
        if ($LASTEXITCODE -ne 0) { throw "Configuration du remote DVC échouée : $($task.Name)" }
        & $dvc cache dir (Join-Path $path "work\$($task.Name)\dvc-cache") --local
        if ($LASTEXITCODE -ne 0) { throw "Configuration cache DVC échouée : $($task.Name)" }
        & $dvc pull -r transfer data/mlops/gold_snapshot.dvc
        if ($LASTEXITCODE -ne 0) { throw "Restauration DVC Gold échouée : $($task.Name)" }
    } finally { Pop-Location }
}
Write-Host "Quatre worktrees machine 2 créés depuis $baseCommit."
git -C $repoPath worktree list
