[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$ReturnRoot)
$ErrorActionPreference = 'Stop'
$manifest = Join-Path $ReturnRoot 'manifest.sha256'
$bundle = Join-Path $ReturnRoot 'machine2-branches.bundle'
if (-not (Test-Path $manifest)) { throw 'Manifest de retour absent.' }
if (-not (Test-Path $bundle)) { throw 'Bundle Git de retour absent.' }
$count = 0
Get-Content $manifest | ForEach-Object {
    if ($_ -match '^([0-9a-fA-F]{64})\s+(.+)$') {
        $expected = $Matches[1].ToLowerInvariant()
        $relative = $Matches[2].TrimStart('*')
        $path = Join-Path $ReturnRoot $relative
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Fichier absent : $relative" }
        $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash.ToLowerInvariant()
        if ($actual -ne $expected) { throw "SHA-256 invalide : $relative" }
        $count++
    }
}
if ($count -eq 0) { throw 'Aucune ligne valide dans le manifeste.' }
$tempRoot = [IO.Path]::GetFullPath($env:TEMP)
$checkRepo = [IO.Path]::GetFullPath((Join-Path $tempRoot ("bn-return-check-" + [guid]::NewGuid().ToString('N'))))
if (-not $checkRepo.StartsWith($tempRoot.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Chemin temporaire de vérification invalide.' }
New-Item -ItemType Directory -Path $checkRepo | Out-Null
try {
    git init --bare $checkRepo | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Initialisation du dépôt temporaire échouée.' }
    git -C $checkRepo bundle verify $bundle
    if ($LASTEXITCODE -ne 0) { throw 'Bundle de branches invalide.' }
} finally { Remove-Item -LiteralPath $checkRepo -Recurse -Force }
Write-Host "Retour machine 2 validé : $count fichiers contrôlés."
