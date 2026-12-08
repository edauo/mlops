[CmdletBinding()]
param([int]$FirstPort = 55440, [int]$LastPort = 55520)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $repo
if ((& git branch --show-current).Trim() -ne 'integration/j12-consolidation') {
    throw 'Ce contrôle ne s''exécute que sur integration/j12-consolidation.'
}

$python = 'C:\Users\mouad\Documents\ChatGPT\Projet mlops\new-chat\.venv\Scripts\python.exe'
$pgBin = 'C:\Program Files\PostgreSQL\17\bin'
foreach ($exe in @('initdb.exe', 'pg_ctl.exe', 'pg_isready.exe', 'createdb.exe', 'psql.exe')) {
    if (-not (Test-Path (Join-Path $pgBin $exe))) { throw "Executable PostgreSQL absent: $exe" }
}
if (-not (Test-Path -LiteralPath $python)) { throw "Python absent: $python" }

$port = $null
for ($candidate = $FirstPort; $candidate -le $LastPort; $candidate++) {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $candidate)
    try { $listener.Start(); $port = $candidate; break }
    catch { continue }
    finally { $listener.Stop() }
}
if ($null -eq $port) { throw "Aucun port libre entre $FirstPort et $LastPort." }

$workRoot = (Resolve-Path (Join-Path $repo 'work')).Path
$runId = [guid]::NewGuid().ToString('N')
$dataDir = Join-Path $workRoot "j12c-pg-$runId"
$logPath = Join-Path $dataDir 'postgres.log'
$sqlPath = Join-Path $dataDir 'load_gold.sql'
$pwFile = Join-Path $workRoot "j12c-pg-$runId.pw"
$adminPassword = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$pgCtl = Join-Path $pgBin 'pg_ctl.exe'
$ready = $false
$envNames = @('MEI_DB_HOST','MEI_DB_PORT','MEI_DB_NAME','MEI_DB_USER','MEI_DB_PASSWORD',
    'MEI_DB_ADMIN_USER','MEI_DB_ADMIN_PASSWORD','MEI_DB_READER_PASSWORD',
    'MEI_DB_PIPELINE_USER','MEI_DB_PIPELINE_PASSWORD','PYTHONPATH','PGPASSWORD','PGCLIENTENCODING')
$oldEnv = @{}
foreach ($name in $envNames) { $oldEnv[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }

try {
    Set-Content -LiteralPath $pwFile -Value $adminPassword -NoNewline -Encoding ascii
    & (Join-Path $pgBin 'initdb.exe') -D $dataDir -U mei_admin "--pwfile=$pwFile" --auth-local=trust --auth-host=scram-sha-256 --encoding=UTF8 --no-sync
    if ($LASTEXITCODE -ne 0) { throw 'initdb a échoué.' }
    Remove-Item -LiteralPath $pwFile -Force
    & $pgCtl -D $dataDir -l $logPath -o "-h 127.0.0.1 -p $port -c listen_addresses=127.0.0.1" -w start
    if ($LASTEXITCODE -ne 0) { throw 'Le serveur PostgreSQL temporaire n''a pas démarré.' }
    $ready = $true
    $env:PGPASSWORD = $adminPassword
    & (Join-Path $pgBin 'createdb.exe') -h 127.0.0.1 -p $port -U mei_admin -O mei_admin mei
    if ($LASTEXITCODE -ne 0) { throw 'La base temporaire mei n''a pas été créée.' }

    $env:MEI_DB_HOST = '127.0.0.1'; $env:MEI_DB_PORT = "$port"; $env:MEI_DB_NAME = 'mei'
    $env:MEI_DB_USER = 'mei_reader'; $env:MEI_DB_PASSWORD = 'j12c-reader-local'
    $env:MEI_DB_ADMIN_USER = 'mei_admin'; $env:MEI_DB_ADMIN_PASSWORD = $adminPassword
    $env:MEI_DB_READER_PASSWORD = 'j12c-reader-local'
    $env:MEI_DB_PIPELINE_USER = 'mei_writer'; $env:MEI_DB_PIPELINE_PASSWORD = 'j12c-writer-local'
    $env:PYTHONPATH = "$repo;$(Join-Path $repo 'work\python-deps')"
    $env:PGCLIENTENCODING = 'UTF8'
    & $python -m app.migrate
    if ($LASTEXITCODE -ne 0) { throw 'Les migrations Gold ont échoué.' }

    $tables = [ordered]@{
        'dim_period' = 'period_key,frequency,starts_on,ends_on'
        'dim_source' = 'source_key,dataset_id,resource_id,source_url,file_path,sha256,sheet_name'
        'dim_indicator' = 'indicator_key,label,domain,unit,definition,measure_type,aggregation,review_status,periodicity,base_year,geography_scope,population_scope'
        'dim_geography' = 'geography_key,label,level,scheme'
        'dim_sector' = 'sector_key,label,scheme'
        'dim_category' = 'category_key,label,dimension_name,scheme'
        'fact_observation' = 'fact_key,domain,grain_key,period_key,indicator_key,source_key,geography_key,sector_key,category_key,value,value_raw,unit,source_row,source_locator'
        'stg_silver_inventory' = 'table_id,domain,source_file,sheet_name,source_sha256,resource_id,dataset_id,source_url,silver_path,row_count,parse_status,publication_status,exclusion_reason'
        'exclusion' = 'exclusion_key,artifact,source_resource_id,reason,disposition'
    }
    $copyLines = foreach ($table in $tables.GetEnumerator()) {
        $csvPath = (Join-Path $repo "data/mlops/gold_snapshot/build/$($table.Key).csv").Replace('\','/')
        if (-not (Test-Path -LiteralPath $csvPath)) { throw "Fichier snapshot absent: $csvPath" }
        "\copy gold.$($table.Key) ($($table.Value)) FROM '$csvPath' WITH (FORMAT csv, HEADER true)"
    }
    Set-Content -LiteralPath $sqlPath -Value $copyLines -Encoding utf8
    & (Join-Path $pgBin 'psql.exe') -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p $port -U mei_admin -d mei -f $sqlPath
    if ($LASTEXITCODE -ne 0) { throw 'Le chargement du snapshot Gold dans PostgreSQL a échoué.' }

    @'
import asyncio
import asyncpg
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app

async def verify():
    conn = await asyncpg.connect(**Settings().admin_database_parameters())
    try:
        checks = await conn.fetchrow("""
            SELECT count(*) AS facts,
              (SELECT count(*) FROM (SELECT source_key, grain_key FROM gold.fact_observation
                 GROUP BY 1,2 HAVING count(*) > 1) d) AS duplicate_grains,
              (SELECT count(*) FROM gold.v_observation WHERE review_status <> 'CANDIDATE') AS review_rows,
              (SELECT count(*) FROM gold.fact_observation f LEFT JOIN gold.dim_source s USING(source_key)
                 WHERE s.source_key IS NULL) AS orphan_sources
            FROM gold.fact_observation
        """)
        assert checks['facts'] == 833471, dict(checks)
        assert checks['duplicate_grains'] == checks['review_rows'] == checks['orphan_sources'] == 0, dict(checks)
    finally:
        await conn.close()

async def comparable_geographies():
    conn = await asyncpg.connect(**Settings().admin_database_parameters())
    try:
        row = await conn.fetchrow("""
            SELECT domain, indicator_key, array_agg(DISTINCT geography ORDER BY geography) AS vals
            FROM gold.v_observation WHERE geography IS NOT NULL
            GROUP BY domain, indicator_key, unit, frequency, geography_scheme, sector_scheme,
                     category_dimension, measure_type, aggregation
            HAVING count(DISTINCT geography) >= 2 ORDER BY domain, indicator_key LIMIT 1
        """)
        assert row is not None, 'Aucune paire comparable de géographies dans le snapshot Gold.'
        return row['domain'], row['indicator_key'], row['vals'][:2]
    finally:
        await conn.close()

asyncio.run(verify())
with TestClient(create_app()) as client:
    health = client.get('/health')
    assert health.status_code == 200, health.text
    domains = client.get('/api/gold/domains')
    assert domains.status_code == 200, domains.text
    domain_rows = domains.json()['items']
    assert sum(row['observations'] for row in domain_rows) == 833471
    assert not any(row['domain'] == 'Education' for row in domain_rows)
    indicators = client.get('/api/gold/indicators', params={'domain':'HCP_Inflation','limit':5})
    assert indicators.status_code == 200, f"GET /api/gold/indicators: HTTP {indicators.status_code}: {indicators.text[:1200]}"
    assert indicators.json()['items'], f"GET /api/gold/indicators returned no rows for HCP_Inflation; domains={domain_rows}"
    indicator = indicators.json()['items'][0]['indicator_key']
    observations = client.get('/api/gold/observations', params={'domain':'HCP_Inflation','limit':5})
    assert observations.status_code == 200 and observations.json()['items'], f"GET /api/gold/observations: HTTP {observations.status_code}: {observations.text[:1200]}"
    series = client.get('/api/gold/timeseries', params={'domain':'HCP_Inflation','indicator':indicator,'limit':5})
    assert series.status_code == 200 and series.json()['items']
    sources = client.get('/api/gold/sources', params={'domain':'Construction','limit':5})
    assert sources.status_code == 200 and sources.json()['items']
    quality = client.get('/api/gold/quality')
    assert quality.status_code == 200
    assert sum(row['published_observations'] for row in quality.json()['domains']) == 833471
    assert all(row['missing_units'] == 0 and row['review_published'] == 0 for row in quality.json()['domains'])
    domain, indicator, values = asyncio.run(comparable_geographies())
    compared = client.post('/api/gold/compare', json={'domain':domain,'indicator':indicator,'dimension':'geography','values':values})
    assert compared.status_code == 200 and compared.json()['compatible'] is True, compared.text
    print({'database':'isolated PostgreSQL 17','facts':833471,'duplicate_grains':0,
           'orphan_sources':0,'review_published':0,'gold_endpoints':7,'health':health.json()})
'@ | & $python -
    if ($LASTEXITCODE -ne 0) { throw 'Un ou plusieurs contrôles PostgreSQL/FastAPI Gold ont échoué.' }
}
finally {
    foreach ($name in $envNames) {
        if ($null -eq $oldEnv[$name]) { [Environment]::SetEnvironmentVariable($name,$null,'Process') }
        else { [Environment]::SetEnvironmentVariable($name,$oldEnv[$name],'Process') }
    }
    if ($ready) { & $pgCtl -D $dataDir -m immediate -w stop | Out-Null }
    $resolved = [System.IO.Path]::GetFullPath($dataDir)
    $expectedPrefix = [System.IO.Path]::GetFullPath($workRoot) + [System.IO.Path]::DirectorySeparatorChar
    if ($resolved.StartsWith($expectedPrefix, [System.StringComparison]::OrdinalIgnoreCase) -and
        (Split-Path -Leaf $resolved).StartsWith('j12c-pg-')) {
        Remove-Item -LiteralPath $resolved -Recurse -Force -ErrorAction SilentlyContinue
    }
    Remove-Item -LiteralPath $pwFile -Force -ErrorAction SilentlyContinue
}
