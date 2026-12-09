# Dot-source from any directory; paths resolve from this script's repository location.
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$workRoot = Join-Path $repoRoot "work\mlops"
foreach ($folder in @("dvc-site-cache", "prefect", "mlflow")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $workRoot $folder) | Out-Null
}
$env:DVC_SITE_CACHE_DIR = Join-Path $workRoot "dvc-site-cache"
$env:PREFECT_HOME = Join-Path $workRoot "prefect"
$mlflowDatabase = (Join-Path $workRoot "mlflow\mlflow.db").Replace("\", "/")
$env:MLFLOW_TRACKING_URI = "sqlite:///$mlflowDatabase"
Set-Location $repoRoot
