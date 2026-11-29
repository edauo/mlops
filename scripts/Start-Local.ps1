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
$settingsJson = & $python -c 'from app.config import Settings; s=Settings(); print(s.model_dump_json(exclude={"db_password"}))'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$settings = $settingsJson | ConvertFrom-Json
switch ($Service) {
    backend { & $python -m uvicorn app.main:app --host 127.0.0.1 --port $settings.api_port }
    frontend {
        & $python -m streamlit run frontend/home.py --server.address 127.0.0.1 --server.port $settings.ui_port --server.headless true --browser.gatherUsageStats false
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
