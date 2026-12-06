# Audit catalogue CKAN — Beyond Numbers

**État au 4 décembre 2026 · catalogue complet collecté, profilage des fichiers bloqué au téléchargement.**

## Résultat et limite d’accès

Le guide API officiel du portail documente CKAN Action API et l’endpoint `https://data.gov.ma/data/api/3/action/package_search`; sa requête d’exemple fixe `rows=10`. Source : [guide API officiel](https://www.data.gov.ma/fr/guide-api).

Le collecteur existant a ensuite été exécuté avec l’accès réseau accordé. Bilan réel : **HTTP 200**, `success=true`, `count=741`, **741/741 jeux** récupérés en pages de 100. Le JSON intégral et son JSONL sont conservés dans ce dossier avec l’horodatage de collecte. Les deux fichiers sont les réponses de catalogue; les 741 jeux sont uniques.

Une tentative d’accès aux distributions de fichiers a échoué de nouveau avec `getaddrinfo failed` / « Hôte inconnu » sur `data.gov.ma` pour les URLs ressources, y compris via PowerShell. **0 ressource nouvelle téléchargée**; les téléchargements ne sont pas déclarés invalides ni refusés par le portail : l’erreur intervient côté résolution réseau de cet environnement. En conséquence, les colonnes, valeurs manquantes et profils de contenu des candidats nouvellement repérés restent inconnus. La commande locale en fin de rapport permet de les télécharger depuis le poste Windows où l’API a fonctionné.

## Périmètre local inspecté

Le dépôt actif est `new-chat/`. Les autres dossiers de premier niveau comprennent des supports de cours temporaires, pas un dépôt alternatif plus pertinent. Aucun fichier n’a été écrasé et aucun code applicatif/pipeline n’a été modifié.

* Présence vérifiée : classeur brut CNSS 2022 `d00ae7d1-67d3-4e90-99ab-2db35c58f810`, 12 448 octets, SHA-256 `96978c6d701c48efdf058c94d3e06fce59fc03fb422a5645036f187a55bee596`; CSV validé correspondant dans `data/processed/`.
* Présence vérifiée : 5 rapports de pipeline CNSS 2022 (deux lots ont chargé 22 lignes, les autres 0).
* Présence vérifiée : candidat chômage HCP fondé sur ressource `24fcc252-a294-484a-87ca-a08b2ab10405`, 99 lignes / 1 089 cellules mises en forme longue. Le rapport local indique 1 066 valeurs observées, 17 manquantes et 6 zéros en revue, mais `binary_provenance_verified=false` et `ingestion_ready=false`. À traiter comme fichier local non authentifié au portail, pas comme acquisition officielle démontrée.
* Aucun binaire IPC ou PIB parmi les fichiers du dépôt. Ces ressources apparaissent dans l’ancien registre avec métadonnées de ressource consultées, mais accès binaire non établi.

## Inventaire dédupliqué attesté avant collecte API

CSV et JSON compagnons : `06_INVENTAIRE_CKAN_PARTIEL.csv` et `.json`. Le filtrage orienté par titre, description, producteur, fréquence, couverture et ressources a retenu **40 jeux distincts et 66 ressources** (UUID de ressource uniques), couvrant les 17 libellés fournis si financement et crédits comptent séparément. La sélection inclut distributions de données et métadonnées lorsqu’elles existent. Les lignes restent par ressource et une même fiche peut se répéter pour plusieurs ressources. Les champs de catalogue absents sont marqués « non précisé »; les grains et clés de jointure marqués « à profiler » ne sont pas inférés.

Domaines repérés dans le catalogue : PIB, inflation/IPC, emploi, financement/crédits, immobilier, entreprises, consommation, régions, industrie, agriculture, tourisme, logistique/transport, numérique/télécommunications, capital humain, énergie, commerce extérieur et assurances. La couverture métier par thèmes figure dans le JSON. Le nombre de ressources par thème du CSV ne doit pas être additionné pour produire un total de jeux : un même jeu peut couvrir plusieurs thèmes.

## Priorités proposées après reprise réseau

1. Télécharger et profiler les distributions des ressources sélectionnées depuis un environnement qui résout le domaine; privilégier CSV/XLSX exploitables et éviter les doublons anciens/nouveaux ou les ressources purement descriptives.
2. Comparer les colonnes, dates et dimensions aux données CNSS 2022 déjà présentes et au candidat HCP chômage local, dont l’origine n’est pas vérifiée. Ne pas réingérer les UUID ou SHA déjà présents.
3. Pour chaque fichier, noter statut HTTP, redirections, type réel, taille et SHA-256, puis mesurer valeurs manquantes, doublons, dates, géographies, granularité et clés avant toute décision d’intégration.

## Conclusions qualité et jointures

* Le CNSS 2022 déjà acquis peut être relié à sa seule ressource via UUID; son profil antérieur établit un grain année × région dans le bloc observé. Il ne mesure pas la demande locale. La ventilation sectorielle et la ventilation régionale sont des marges, pas un croisement région × secteur.
* Le candidat chômage local est au grain annoncé année × milieu × région × sexe; la provenance binaire n’étant pas vérifiée, pas de jointure publiée avec CNSS. CKAN confirme désormais la fiche `e8c95426-bde8-4ae0-95a0-b13ecf2ff4b6`, couverture 2015–2025 et géographie régionale/nationale, fréquence annuelle; contenu toujours non authentifié localement.
* L’IPC mensuel est décrit dans la fiche HCP comme fréquence mensuelle, géographie locale/nationale et désagrégation villes/divisions/groupes, dates annoncées 2017-01-01 à 2026-08-31. Ce sont des métadonnées de fiche, pas des colonnes ou cellules profilées. Source officielle : [fiche IPC mensuel HCP](https://www.data.gov.ma/data/fr/dataset/data_i4166).
* La couverture, les unités, le grain et les clés de PIB demeurent inconnus dans les preuves consultées; le rapport précédent notait un refus HTTP 403 du téléchargement.
* CKAN fournit maintenant les UUIDs des ressources de crédit BAM et plusieurs fiches HCP trimestrielles de PIB, séries d’export/import, consommation et des secteurs. Les dates, fréquences et géographies disponibles sont reportées depuis le catalogue dans le CSV. Les colonnes, unités et jointures restent à lire dans les binaires.

Un champ géographique ou temporel commun ne suffit pas à valider une jointure : identifier l’unité statistique, le millésime de référence, la nomenclature et l’unicité de la clé à partir des données effectivement lues.

## Reprise locale des téléchargements

Depuis la racine `new-chat` avec accès réseau PowerShell, cette commande lit l’inventaire sélectionné, ne suit que les liens HTTPS de `data.gov.ma`, et écrit chaque binaire sous `data/audit-acquisitions/<ressource_id>/<sha256>.<extension>`. Elle ne touche pas à `data/raw`, `data/processed` ni aux fichiers déjà présents; les fichiers au même chemin sont conservés.

```powershell
$inventory = Import-Csv .\docs\jalon_02_audit_donnees\06_INVENTAIRE_CKAN_PARTIEL.csv
foreach ($row in $inventory) {
  if ($row.download_url -notmatch '^https://(www\.)?data\.gov\.ma/') { continue }
  $stage = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
  try {
    $response = Invoke-WebRequest -Uri $row.download_url -Method Get -MaximumRedirection 5 -TimeoutSec 60 -OutFile $stage -PassThru -ErrorAction Stop
    $hash = (Get-FileHash -LiteralPath $stage -Algorithm SHA256).Hash.ToLowerInvariant()
    $ext = switch ($row.format.ToUpperInvariant()) { 'XLSX' { '.xlsx' } 'XLS' { '.xls' } 'CSV' { '.csv' } 'ODS' { '.ods' } 'JSON' { '.json' } 'TSV' { '.tsv' } default { '.bin' } }
    $dir = Join-Path 'data\audit-acquisitions' $row.ressource_id
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $target = Join-Path $dir ($hash + $ext)
    if (-not (Test-Path -LiteralPath $target)) { Move-Item -LiteralPath $stage -Destination $target }
    [pscustomobject]@{ jeu_id=$row.jeu_id; ressource_id=$row.ressource_id; http_status=[int]$response.StatusCode; bytes=(Get-Item -LiteralPath $target).Length; sha256=$hash; path=$target }
  } catch {
    [pscustomobject]@{ jeu_id=$row.jeu_id; ressource_id=$row.ressource_id; error=$_.Exception.Message }
  } finally { Remove-Item -LiteralPath $stage -ErrorAction SilentlyContinue }
} | Export-Csv .\docs\jalon_02_audit_donnees\07_RESULTATS_TELECHARGEMENT.csv -NoTypeInformation -Encoding utf8
```
