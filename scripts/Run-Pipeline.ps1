[CmdletBinding()]
param([switch]$Offline)

$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $env:PREFECT_HOME = Join-Path (Get-Location).Path 'work/prefect'
    $env:PREFECT_SERVER_ANALYTICS_ENABLED = 'false'
    $env:NO_PROXY = ($env:NO_PROXY + ',localhost,127.0.0.1').Trim(',')
    # Le client Prefect peut utiliser les proxys HTTP(S) sans module SOCKS.
    if ($env:HTTPS_PROXY -and $env:ALL_PROXY -match '^socks') {
        Remove-Item Env:ALL_PROXY
    }
    $options = @()
    if ($Offline) { $options += '--offline' }
    & ./.venv/Scripts/python.exe -m app.data_pipeline.flow @options
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
