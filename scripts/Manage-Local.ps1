[CmdletBinding()]
param(
    [ValidateSet('up', 'down', 'restart', 'status', 'logs', 'pipeline')]
    [string]$Action = 'up'
)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)

$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) {
    throw 'Docker CLI est absent. Installez Docker Desktop, configurez .env, puis relancez ce script.'
}

if ($Action -eq 'up') {
    if (-not (Test-Path '.env')) { throw 'Copiez .env.example vers .env et configurez les trois mots de passe DB.' }
    & docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw 'Configuration Compose invalide ou variables d’environnement manquantes.' }
    & docker compose up -d --build
    exit $LASTEXITCODE
}

if ($Action -eq 'down') {
    # Arrête les conteneurs sans supprimer le volume PostgreSQL persistant.
    & docker compose down --remove-orphans
    exit $LASTEXITCODE
}

if ($Action -eq 'restart') {
    & docker compose restart postgres backend frontend
    exit $LASTEXITCODE
}

if ($Action -eq 'status') {
    & docker compose ps
    foreach ($url in @('http://127.0.0.1:8003/health',
                       'http://127.0.0.1:8003/api/assistant/status',
                       'http://127.0.0.1:8503/_stcore/health')) {
        try {
            $response = Invoke-WebRequest -Uri $url -TimeoutSec 5 -UseBasicParsing
            Write-Output "$($response.StatusCode) $url"
        } catch {
            Write-Output "INDISPONIBLE $url"
        }
    }
    exit 0
}

if ($Action -eq 'logs') {
    & docker compose logs --tail 100 --follow postgres migrate backend frontend
    exit $LASTEXITCODE
}

if ($Action -eq 'pipeline') {
    & docker compose --profile pipeline run --rm pipeline
    if ($LASTEXITCODE -ne 0) { throw 'Le pipeline Data Engineering a échoué.' }
    if (-not (Test-Path '.venv/Scripts/python.exe')) {
        throw 'Créez .venv et installez le groupe assistant avant de reconstruire le snapshot et le RAG.'
    }
    $env:PYTHONPATH = (Get-Location).Path
    $env:DVC_SITE_CACHE_DIR = Join-Path (Get-Location).Path 'work/dvc-site-cache'
    $env:DO_NOT_TRACK = 'true'
    & ./.venv/Scripts/python.exe -m app.mlops.snapshot --output data/mlops/observations.csv
    if ($LASTEXITCODE -ne 0) { throw 'Export du snapshot PostgreSQL impossible.' }
    & ./.venv/Scripts/dvc.exe add data/mlops/observations.csv
    if ($LASTEXITCODE -ne 0) { throw 'Versionnement DVC du snapshot impossible.' }
    & ./scripts/Run-Assistant-RAG.ps1
    exit $LASTEXITCODE
}
