[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('backend', 'frontend', 'migrate', 'mlflow')]
    [string]$Service
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$env:PYTHONPATH = (Get-Location).Path
switch ($Service) {
    backend {
        $apiPort = & $python -c 'from app.config import Settings; print(Settings().api_port)'
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $python -m uvicorn app.main:app --host 127.0.0.1 --port $apiPort
    }
    frontend {
        $uiPort = & $python -c 'from app.config import Settings; print(Settings().ui_port)'
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $python -m streamlit run frontend/home.py --server.address 127.0.0.1 --server.port $uiPort --server.headless true --browser.gatherUsageStats false
    }
    migrate { & $python -m app.migrate }
    mlflow {
        New-Item -ItemType Directory -Force 'work' | Out-Null
        $env:MLFLOW_DISABLE_TELEMETRY = '1'
        $env:MLFLOW_DISABLE_AGENT_HINT = '1'
        & $python -m mlflow server --workers 1 --host 127.0.0.1 --port 5003 --backend-store-uri sqlite:///work/mei-mlflow.sqlite3 --artifacts-destination ./work/mlflow-artifacts
    }
}
exit $LASTEXITCODE
