[CmdletBinding()]
param(
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$dvc = (Resolve-Path '.venv/Scripts/dvc.exe').Path
$env:PYTHONPATH = (Get-Location).Path
$env:DVC_SITE_CACHE_DIR = Join-Path (Get-Location).Path 'work/dvc-site-cache'
$env:PREFECT_HOME = Join-Path (Get-Location).Path 'work/prefect'
$env:MLFLOW_TRACKING_URI = 'sqlite:///work/mei-mlflow.sqlite3'
$env:MLFLOW_DISABLE_AGENT_HINT = '1'
$env:MLFLOW_DISABLE_TELEMETRY = '1'
$env:DO_NOT_TRACK = 'true'
$env:PREFECT_SERVER_ANALYTICS_ENABLED = 'false'

& $python -m app.mlops.snapshot --output data/mlops/observations.csv
if ($LASTEXITCODE -ne 0) { throw 'L''export des faits PostgreSQL a échoué.' }

& $dvc add data/mlops/observations.csv
if ($LASTEXITCODE -ne 0) { throw 'Le versionnement DVC du snapshot a échoué.' }

if ($Force) {
    & $dvc repro --force ml_feasibility
} else {
    & $dvc repro ml_feasibility
}
if ($LASTEXITCODE -ne 0) { throw 'Le workflow Prefect/MLflow de faisabilité a échoué.' }

& $dvc push
if ($LASTEXITCODE -ne 0) { throw 'La sauvegarde dans le remote DVC local a échoué.' }

& $dvc status -c
if ($LASTEXITCODE -ne 0) { throw 'La vérification du cache distant DVC a échoué.' }
