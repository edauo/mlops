[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [ValidateSet('App', 'Lab', 'Tool')]
    [string]$Mode,
    [ValidateSet('Orange', 'H2O', 'FLAML')]
    [string]$Tool
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { throw 'Environnement candidat absent: créez .venv dans work-unified.' }
$env:PYTHONPATH = (Get-Location).Path
$env:DVC_SITE_CACHE_DIR = Join-Path (Get-Location) 'work\dvc-site-cache'
$env:PREFECT_HOME = Join-Path (Get-Location) 'work\mlops\prefect'
$env:MLFLOW_DISABLE_TELEMETRY = '1'
$env:MLFLOW_DISABLE_AGENT_HINT = '1'
New-Item -ItemType Directory -Force $env:DVC_SITE_CACHE_DIR, $env:PREFECT_HOME, 'work\logs' | Out-Null

function Start-LoggedProcess([string]$File, [string[]]$Arguments, [string]$LogName) {
    $out = Join-Path (Get-Location) "work\logs\$LogName.out.log"
    $err = Join-Path (Get-Location) "work\logs\$LogName.err.log"
    Start-Process -FilePath $File -ArgumentList $Arguments -WorkingDirectory (Get-Location).Path `
        -RedirectStandardOutput $out -RedirectStandardError $err -WindowStyle Hidden | Out-Null
    Write-Output "$LogName démarré; journaux: $out"
}

if ($Mode -eq 'App') {
    $db = & $python -c 'from app.config import Settings; s=Settings(); print(chr(124).join(map(str,(s.db_host,s.db_port,s.api_port,s.ui_port))))'
    if ($LASTEXITCODE -ne 0) { throw 'Lecture de la configuration de ports échouée.' }
    $dbHost, $dbPort, $apiPort, $uiPort = $db -split '\|'
    $tcp = [Net.Sockets.TcpClient]::new()
    try { $tcp.Connect($dbHost, [int]$dbPort) } catch {
        $docker = Get-Command docker -ErrorAction SilentlyContinue
        if (-not $docker) { throw "PostgreSQL indisponible sur ${dbHost}:$dbPort et Docker absent. Démarrez le PostgreSQL local configuré puis relancez App." }
        if (-not (Test-Path '.env')) { throw 'PostgreSQL arrêté; créez/configurez .env depuis .env.example avant de démarrer le service Compose.' }
        & docker compose up -d postgres
        if ($LASTEXITCODE -ne 0) { throw 'Démarrage du service PostgreSQL Compose impossible.' }
        Start-Sleep -Seconds 3
        $tcp.Connect($dbHost, [int]$dbPort)
    } finally { $tcp.Dispose() }
    Start-LoggedProcess $python @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port',$apiPort) 'api'
    Start-LoggedProcess $python @('-m','streamlit','run','frontend/home.py','--server.address','127.0.0.1','--server.port',$uiPort,'--server.headless','true','--browser.gatherUsageStats','false') 'streamlit'
    Write-Output "App: PostgreSQL $dbHost`:$dbPort, API http://127.0.0.1:$apiPort, Streamlit http://127.0.0.1:$uiPort"
    exit 0
}

if ($Mode -eq 'Lab') {
    $db = Join-Path (Get-Location) 'work\mlops\mlflow.db'
    $artifacts = Join-Path (Get-Location) 'work\mlops\artifacts'
    New-Item -ItemType Directory -Force (Split-Path $db), $artifacts | Out-Null
    $uri = 'sqlite:///' + ($db -replace '\\','/')
    Start-LoggedProcess $python @('-m','mlflow','server','--workers','1','--host','127.0.0.1','--port','5003','--backend-store-uri',$uri,'--artifacts-destination',$artifacts) 'mlflow'
    Write-Output 'Laboratoire: environnement .venv et DVC/Prefect isolés; MLflow http://127.0.0.1:5003.'
    Write-Output 'Historique: consulter reports/mlops/experiment_catalog.csv; ses liens pointent vers les sauvegardes originales.'
    exit 0
}

if (-not $Tool) { throw 'Mode Tool exige -Tool Orange, H2O ou FLAML.' }
$toolFile = switch ($Tool) {
    Orange { 'requirements-ml-orange-py312.lock' }
    H2O { 'requirements-ml-h2o-py314.txt' }
    FLAML { 'requirements-ml-flaml-py314.txt' }
}
Write-Output "Profil $Tool déclaré dans $toolFile. Activez un environnement dédié compatible avant l'exécution; aucun entraînement n'est lancé par ce point d'entrée."
