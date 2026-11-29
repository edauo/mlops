# Rejoue les contrôles sur les cellules relevées, sans dépendance extérieure.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$releves = Import-Csv -LiteralPath (Join-Path $PSScriptRoot 'releves_cnss.csv')

$releves | Group-Object millesime, dimension | ForEach-Object {
    $lignes = $_.Group
    $details = @($lignes | Where-Object type_ligne -eq 'detail')
    $totaux = @($lignes | Where-Object type_ligne -eq 'total')
    if ($totaux.Count -ne 1 -or $details.Count -eq 0) {
        throw ('Bloc de relevé invalide ' + $_.Name)
    }
    $total = [int]$totaux[0].nombre
    if ($total -le 0) { throw ('Total invalide ' + $_.Name) }

    $manquantes = @($details | Where-Object {
        -not $_.categorie -or $_.nombre -eq '' -or $_.part_affichee_pct -eq ''
    }).Count
    $valides = @($details | Where-Object { $_.nombre -match '^-?\d+$' })
    $somme = ($valides | Measure-Object -Property nombre -Sum).Sum
    $parts = $details | Where-Object { $_.part_affichee_pct -match '^\d+$' }
    $ecartsArrondi = @($valides | Where-Object {
        [math]::Round(100.0 * [int]$_.nombre / $total, 0, 'AwayFromZero') -ne [int]$_.part_affichee_pct
    }).Count
    [pscustomobject]@{
        Bloc = $_.Name
        Perimetre = if ($_.Name -eq '2021, region') { 'partiel' } else { 'bloc complet' }
        Details = $details.Count
        ClesDupliquees = @($details | Group-Object categorie | Where-Object Count -gt 1).Count
        LignesCritiquesVides = $manquantes
        EffectifsNulsOuNegatifs = @($valides | Where-Object { [int]$_.nombre -le 0 }).Count
        SommeDetails = $somme
        TotalAffiche = $total
        SommePartsAfficheesPct = ($parts | Measure-Object -Property part_affichee_pct -Sum).Sum
        EcartsArrondi = $ecartsArrondi
    }
}

$regions2021 = @($releves | Where-Object {
    $_.millesime -eq '2021' -and $_.dimension -eq 'region' -and $_.type_ligne -eq 'detail'
} | Select-Object -ExpandProperty categorie)
$regions2022 = @($releves | Where-Object {
    $_.millesime -eq '2022' -and $_.dimension -eq 'region' -and $_.type_ligne -eq 'detail'
} | Select-Object -ExpandProperty categorie)
[pscustomobject]@{
    Bloc = 'Correspondance régionale partielle'
    Libelles2021Observes = $regions2021.Count
    AppariementsExacts = @($regions2021 | Where-Object { $_ -cin $regions2022 }).Count
    NonAppariesParmiLesReleves2021 = @($regions2021 | Where-Object { $_ -cnotin $regions2022 }).Count
    HorsReleve2021 = @($regions2022 | Where-Object { $_ -cnotin $regions2021 }).Count
}
