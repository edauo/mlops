[CmdletBinding()]
param([string]$InstallRoot = (Join-Path $env:USERPROFILE 'Beyond-Numbers-ML'))
$ErrorActionPreference = 'Stop'
$repoPath = Join-Path $InstallRoot 'repo'
$out = Join-Path $InstallRoot 'Beyond-Numbers-ML-Return'
if (-not (Test-Path $repoPath)) { throw 'Dépôt campagne introuvable.' }
if (Test-Path $out) { throw "Le dossier de retour existe déjà : $out" }
New-Item -ItemType Directory -Path $out -Force | Out-Null
$refs = @('feature/ml-inflation','feature/ml-unemployment','feature/ml-credit','feature/ml-anomalies')
$args = @('bundle','create',(Join-Path $out 'machine2-branches.bundle')) + $refs
git -C $repoPath @args
if ($LASTEXITCODE -ne 0) { throw 'Création du bundle de retour échouée.' }
git -C $repoPath bundle verify (Join-Path $out 'machine2-branches.bundle')
if ($LASTEXITCODE -ne 0) { throw 'Vérification du bundle de retour échouée.' }
foreach ($name in @('work-ml-inflation','work-ml-unemployment','work-ml-credit','work-ml-anomalies')) {
    $root = Join-Path $InstallRoot $name
    $target = Join-Path $out $name
    New-Item -ItemType Directory -Path $target -Force | Out-Null
    $domain = $name.Replace('work-ml-','')
    foreach ($folder in @('reports','models',"data\ml\$domain")) {
        $source = Join-Path $root $folder
        if (Test-Path $source) {
            $destination = Join-Path $target $folder
            New-Item -ItemType Directory -Path (Split-Path -Parent $destination) -Force | Out-Null
            Copy-Item $source $destination -Recurse -Force
        }
    }
    $mlflow = Join-Path $root "work\$name\mlflow"
    if (Test-Path $mlflow) { Copy-Item $mlflow (Join-Path $target 'mlflow-export') -Recurse -Force }
}
Get-ChildItem $out -Recurse -File | ForEach-Object {
    $relative = [IO.Path]::GetRelativePath($out, $_.FullName)
    "$(Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName | ForEach-Object Hash)  $relative"
} | Set-Content (Join-Path $out 'manifest.sha256') -Encoding utf8
Write-Host "Export prêt : $out"
Write-Host 'Les bases MLflow sont exportées séparément par worktree; ne pas les fusionner. Copier ce dossier vers la machine 1.'
