[CmdletBinding()]
param(
    [int]$FirstPort = 55440,
    [int]$LastPort = 55520
)

$ErrorActionPreference = "Stop"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $repo

$branch = (& git branch --show-current).Trim()
if ($branch -ne "integration/j12-consolidation") {
    throw "Branche attendue: integration/j12-consolidation; branche courante: $branch"
}

$python = "C:\Users\mouad\Documents\ChatGPT\Projet mlops\new-chat\.venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Interpréteur Python local introuvable: $python"
}
& docker image inspect postgres:17 *> $null
if ($LASTEXITCODE -ne 0) {
    throw "L'image postgres:17 doit être disponible localement. Le script ne télécharge pas d'image."
}

$port = $null
for ($candidate = $FirstPort; $candidate -le $LastPort; $candidate++) {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $candidate)
    try {
        $listener.Start()
        $port = $candidate
        break
    }
    catch {
        continue
    }
    finally {
        $listener.Stop()
    }
}
if ($null -eq $port) {
    throw "Aucun port libre entre $FirstPort et $LastPort. Aucun conteneur n'a été démarré."
}

$containerName = "bn-j12c-isolated-$([guid]::NewGuid().ToString('N').Substring(0, 10))"
$adminPassword = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
$readerPassword = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
$writerPassword = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
$containerCreated = $false
$environmentNames = @(
    "MEI_DB_HOST", "MEI_DB_PORT", "MEI_DB_NAME", "MEI_DB_USER", "MEI_DB_PASSWORD",
    "MEI_DB_ADMIN_USER", "MEI_DB_ADMIN_PASSWORD", "MEI_DB_READER_PASSWORD",
    "MEI_DB_PIPELINE_USER", "MEI_DB_PIPELINE_PASSWORD", "PYTHONPATH"
)
$oldEnvironment = @{}
foreach ($name in $environmentNames) {
    $oldEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
}

try {
    & docker run --detach --rm --name $containerName `
        --publish "127.0.0.1:${port}:5432" `
        --env "POSTGRES_USER=mei_admin" `
        --env "POSTGRES_PASSWORD=$adminPassword" `
        --env "POSTGRES_DB=mei" `
        postgres:17 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Docker n'a pas démarré le conteneur isolé. Aucun conteneur existant n'a été arrêté."
    }
    $containerCreated = $true

    $ready = $false
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        & docker exec $containerName pg_isready -U mei_admin -d mei *> $null
        if ($LASTEXITCODE -eq 0) {
            $ready = $true
            break
        }
        Start-Sleep -Seconds 2
    }
    if (-not $ready) {
        throw "PostgreSQL isolé n'est pas prêt après 120 secondes."
    }

    $env:MEI_DB_HOST = "127.0.0.1"
    $env:MEI_DB_PORT = "$port"
    $env:MEI_DB_NAME = "mei"
    $env:MEI_DB_USER = "mei_reader"
    $env:MEI_DB_PASSWORD = $readerPassword
    $env:MEI_DB_ADMIN_USER = "mei_admin"
    $env:MEI_DB_ADMIN_PASSWORD = $adminPassword
    $env:MEI_DB_READER_PASSWORD = $readerPassword
    $env:MEI_DB_PIPELINE_USER = "mei_writer"
    $env:MEI_DB_PIPELINE_PASSWORD = $writerPassword
    $env:PYTHONPATH = "$repo;$(Join-Path $repo 'work\python-deps')"

    & $python -m app.migrate
    if ($LASTEXITCODE -ne 0) { throw "Les migrations isolées ont échoué." }

    & $python -m app.data_pipeline.gold --run
    if ($LASTEXITCODE -ne 0) { throw "Le chargement Gold dans la base isolée a échoué." }

    @'
import asyncio
import asyncpg
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app

async def compare_values():
    conn = await asyncpg.connect(**Settings().admin_database_parameters())
    try:
        row = await conn.fetchrow("""
            SELECT domain, indicator_key, array_agg(DISTINCT geography ORDER BY geography) AS geo_values
            FROM gold.v_observation
            WHERE geography IS NOT NULL
            GROUP BY domain, indicator_key, unit, frequency, geography_scheme, sector_scheme,
                     category_dimension, measure_type, aggregation
            HAVING count(DISTINCT geography) >= 2
            ORDER BY domain, indicator_key LIMIT 1
        """)
        if row is None:
            raise AssertionError("Aucune paire comparable de géographies dans Gold.")
        return row["domain"], row["indicator_key"], row["geo_values"][:2]
    finally:
        await conn.close()

with TestClient(create_app()) as client:
    domains = client.get("/api/gold/domains")
    assert domains.status_code == 200, domains.text
    domain_rows = domains.json()["items"]
    assert sum(row["observations"] for row in domain_rows) == 833471
    assert not any(row["domain"] == "Education" for row in domain_rows)

    indicators = client.get("/api/gold/indicators", params={"domain": "HCP_Inflation", "limit": 5})
    assert indicators.status_code == 200 and indicators.json()["items"]
    indicator = indicators.json()["items"][0]["indicator_key"]

    observations = client.get("/api/gold/observations", params={"domain": "HCP_Inflation", "limit": 5})
    assert observations.status_code == 200 and observations.json()["items"]

    series = client.get("/api/gold/timeseries", params={
        "domain": "HCP_Inflation", "indicator": indicator, "limit": 5
    })
    assert series.status_code == 200 and series.json()["items"]

    sources = client.get("/api/gold/sources", params={"domain": "Construction", "limit": 5})
    assert sources.status_code == 200 and sources.json()["items"]

    quality = client.get("/api/gold/quality")
    assert quality.status_code == 200
    assert sum(row["published_observations"] for row in quality.json()["domains"]) == 833471
    assert all(row["missing_units"] == 0 and row["review_published"] == 0
               for row in quality.json()["domains"])

    domain, compare_indicator, values = asyncio.run(compare_values())
    compared = client.post("/api/gold/compare", json={
        "domain": domain, "indicator": compare_indicator,
        "dimension": "geography", "values": values
    })
    assert compared.status_code == 200, compared.text
    assert compared.json()["compatible"] is True

    print({"published_domains": len(domain_rows), "published_facts": 833471,
           "gold_endpoints_validated": 7, "compare_domain": domain})
'@ | & $python -
    if ($LASTEXITCODE -ne 0) { throw "Un ou plusieurs endpoints Gold FastAPI ont échoué." }
}
finally {
    foreach ($name in $environmentNames) {
        if ($null -eq $oldEnvironment[$name]) {
            [Environment]::SetEnvironmentVariable($name, $null, "Process")
        }
        else {
            [Environment]::SetEnvironmentVariable($name, $oldEnvironment[$name], "Process")
        }
    }
    if ($containerCreated) {
        & docker stop $containerName *> $null
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Nettoyage du conteneur temporaire à vérifier: $containerName"
        }
    }
}
