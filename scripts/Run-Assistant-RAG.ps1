[CmdletBinding()]
param([switch]$Force)

$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = (Resolve-Path '.venv/Scripts/python.exe').Path
$dvc = (Resolve-Path '.venv/Scripts/dvc.exe').Path
$env:PYTHONPATH = (Get-Location).Path
$env:DVC_SITE_CACHE_DIR = Join-Path (Get-Location).Path 'work/dvc-site-cache'
$env:DO_NOT_TRACK = 'true'
if ($Force) {
    & $dvc repro --force rag_corpus rag_index
} else {
    & $dvc repro rag_corpus rag_index
}
if ($LASTEXITCODE -ne 0) { throw "La reconstruction DVC du corpus ou de l’index RAG a échoué." }
& $dvc push
if ($LASTEXITCODE -ne 0) { throw "La copie des artefacts RAG vers le remote DVC local a échoué." }
& $dvc status -c
if ($LASTEXITCODE -ne 0) { throw 'La vérification du cache distant DVC a échoué.' }
