[CmdletBinding()]
param(
    [string]$PythonCommand = 'python',
    [string]$VenvPath = ''
)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$projectRoot = Split-Path -Parent $repoRoot
$packageRoot = Join-Path $projectRoot 'Beyond-Numbers-ML-Transfer'
$remotePath = Join-Path $packageRoot 'dvc-remote'
if (-not $VenvPath) { $VenvPath = Join-Path $projectRoot '.venv-ml-campaign' }
$expectedCommit = '1cb8e16ca34e4a89db7fec39a15174d177760c8a'
$tasks = @(
    @{ Path = (Join-Path $projectRoot 'work-ml-gdp'); Branch = 'feature/ml-gdp'; Name = 'ml-gdp' },
    @{ Path = (Join-Path $projectRoot 'work-ml-regions'); Branch = 'feature/ml-regions'; Name = 'ml-regions' },
    @{ Path = (Join-Path $projectRoot 'work-mlops'); Branch = 'feature/mlops-infrastructure'; Name = 'mlops' },
    @{ Path = (Join-Path $projectRoot 'work-ml-inflation'); Branch = 'feature/ml-inflation'; Name = 'ml-inflation' },
    @{ Path = (Join-Path $projectRoot 'work-ml-unemployment'); Branch = 'feature/ml-unemployment'; Name = 'ml-unemployment' },
    @{ Path = (Join-Path $projectRoot 'work-ml-credit'); Branch = 'feature/ml-credit'; Name = 'ml-credit' },
    @{ Path = (Join-Path $projectRoot 'work-ml-anomalies'); Branch = 'feature/ml-anomalies'; Name = 'ml-anomalies' }
)
if (-not (Test-Path (Join-Path $remotePath 'files\md5'))) { throw "DVC transfer remote not found: $remotePath" }
$pythonVersion = & $PythonCommand --version 2>&1
if ($LASTEXITCODE -ne 0 -or $pythonVersion -notmatch 'Python 3\.14\.') { throw "Python 3.14 is required; found: $pythonVersion" }

if (-not (Test-Path $VenvPath)) {
    & $PythonCommand -m venv $VenvPath
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the shared ML campaign environment.' }
}
$python = Join-Path $VenvPath 'Scripts\python.exe'
$dvc = Join-Path $VenvPath 'Scripts\dvc.exe'
& $python -m pip install -r (Join-Path $repoRoot 'requirements-ml-campaign.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Restore PyPI/index DNS access and rerun this script.' }
if (-not (Test-Path $dvc)) { throw 'DVC was not installed from the pinned lock file.' }

foreach ($task in $tasks) {
    if (-not (Test-Path $task.Path)) { throw "Worktree missing: $($task.Path)" }
    $branch = (git -C $task.Path branch --show-current).Trim()
    $commit = (git -C $task.Path rev-parse HEAD).Trim()
    git -C $task.Path merge-base --is-ancestor $expectedCommit $commit 2>$null
    $hasCommonBase = $LASTEXITCODE -eq 0
    $changes = git -C $task.Path status --porcelain
    if (-not $hasCommonBase -or $branch -ne $task.Branch -or $changes) {
        throw "Git baseline check failed for $($task.Name): branch=$branch commit=$commit"
    }
    $worktreeVenv = Join-Path $task.Path '.venv'
    if (-not (Test-Path $worktreeVenv)) {
        New-Item -ItemType Junction -Path $worktreeVenv -Target $VenvPath | Out-Null
    } else {
        $venvItem = Get-Item -LiteralPath $worktreeVenv -Force
        if (($venvItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0 -or
            [IO.Path]::GetFullPath($venvItem.Target) -ne [IO.Path]::GetFullPath($VenvPath)) {
            throw "Unexpected .venv path in $($task.Name); refusing to replace it."
        }
    }
    $workRoot = Join-Path $task.Path "work\$($task.Name)"
    $cachePath = Join-Path $workRoot 'dvc-cache'
    $siteCachePath = Join-Path $workRoot 'dvc-site-cache'
    $remoteCache = Join-Path $workRoot 'mlflow'
    $artifacts = Join-Path $workRoot 'artifacts'
    $prefectHome = Join-Path $workRoot 'prefect'
    New-Item -ItemType Directory -Path $cachePath,$siteCachePath,$remoteCache,$artifacts,$prefectHome -Force | Out-Null
    $sqlitePath = (Join-Path $remoteCache 'mlflow.db').Replace('\','/')
    $activationScript = @"
`$env:DVC_SITE_CACHE_DIR = `"$siteCachePath`"
`$env:PREFECT_HOME = `"$prefectHome`"
`$env:MLFLOW_TRACKING_URI = `"sqlite:///$sqlitePath`"
"@
    Set-Content -LiteralPath (Join-Path $workRoot 'activate_ml_environment.ps1') -Value $activationScript -Encoding utf8
    $previousDvcSiteCache = $env:DVC_SITE_CACHE_DIR
    Push-Location $task.Path
    try {
        $env:DVC_SITE_CACHE_DIR = $siteCachePath
        & $dvc remote add --local --force transfer $remotePath
        if ($LASTEXITCODE -ne 0) { throw "Could not configure DVC transfer remote for $($task.Name)." }
        & $dvc cache dir $cachePath --local
        if ($LASTEXITCODE -ne 0) { throw "Could not set isolated DVC cache for $($task.Name)." }
        & $dvc pull -r transfer data/mlops/gold_snapshot.dvc
        if ($LASTEXITCODE -ne 0) { throw "DVC Gold restore failed for $($task.Name)." }
        $factPath = Join-Path $task.Path 'data\mlops\gold_snapshot\build\fact_observation.csv'
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $factPath).Hash.ToLowerInvariant()
        if ($hash -ne '3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24') {
            throw "Gold SHA-256 mismatch for $($task.Name): $hash"
        }
        & $dvc status data/mlops/gold_snapshot.dvc
        if ($LASTEXITCODE -ne 0) { throw "DVC status failed for $($task.Name)." }
        Write-Host "$($task.Name): Git and Gold checks passed ($hash)"
    } finally {
        Pop-Location
        if ($null -eq $previousDvcSiteCache) { Remove-Item Env:DVC_SITE_CACHE_DIR -ErrorAction SilentlyContinue }
        else { $env:DVC_SITE_CACHE_DIR = $previousDvcSiteCache }
    }
}
Write-Host "Single-machine environment and seven worktrees are ready. Python: $python"
