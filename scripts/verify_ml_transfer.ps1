[CmdletBinding()]
param([string]$PackageRoot = (Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference = 'Stop'
Push-Location $PackageRoot
try {
    Get-Content manifest.sha256 | ForEach-Object {
        if ($_ -match '^([0-9a-f]{64})\s+\*?(.+)$') {
            $expected = $Matches[1]; $relative = $Matches[2]
            $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $PackageRoot $relative)).Hash.ToLowerInvariant()
            if ($actual -ne $expected) { throw "Empreinte incorrecte : $relative" }
        }
    }
    git bundle verify (Join-Path $PackageRoot 'git.bundle')
    if ($LASTEXITCODE -ne 0) { throw 'Bundle Git non valide.' }
    $pointer = Get-Content (Join-Path $PackageRoot 'repo_refs\gold_snapshot.dvc') -Raw
    if ($pointer -notmatch '179edad9d1eb67091c624cf3aa2f1464\.dir') { throw 'Pointeur DVC Gold inattendu.' }
    $fact = Join-Path $PackageRoot 'gold_snapshot\build\fact_observation.csv'
    $factHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $fact).Hash.ToLowerInvariant()
    if ($factHash -ne '3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24') { throw 'SHA-256 du Gold incompatible.' }
    Write-Host "Bundle, manifeste, référence DVC et Gold vérifiés. Faits SHA-256 : $factHash"
} finally { Pop-Location }
