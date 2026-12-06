# Reprise du data cleaning et de l’audit Beyond Numbers

Run final : `20261204T171741Z` (UTC), exécuté le 4 décembre 2026. Le script relit les ressources déjà présentes dans `data/raw`; il ne fait aucun appel réseau et ne télécharge aucune des 19 ressources déjà différées.

## Résultat d’ensemble

| Contrôle | Résultat |
|---|---:|
| Thèmes présents | 20 |
| Fichiers métier dans `data/raw` | 317 |
| Fichiers lus | 317 (270 CSV/XLSX et 47 XLS via `xlrd`) |
| Feuilles et tables inventoriées | 683 |
| Tables structurées écrites en Silver | 123 |
| Lignes Silver | 209 731 |
| Feuilles mises en quarantaine structurelle | 431 |
| Feuilles vides | 72 |
| Feuilles de métadonnées | 51 |
| Séries HCP isolées pour revue métier | 6 |
| Fichiers dont le SHA-256 correspond au manifeste de collecte | 317/317 |
| Fichiers bruts modifiés | 0 |

Le miroir CNSS `data/raw/CNSS/96978c6d701c48efdf058c94d3e06fce59fc03fb422a5645036f187a55bee596/source.xlsx` n’a pas de ligne manifeste par chemin; son SHA-256 exact permet de le relier à la ressource officielle CNSS. Les 317 fichiers sont ainsi reliés au manifeste par chemin ou empreinte.

Les 431 feuilles en quarantaine n’ont pas été supprimées. Le rapport donne, pour chacune, le fichier, la feuille, l’empreinte, un aperçu et le motif. Les formats XLS sont maintenant lus; Construction comprend 329 feuilles, dont 26 retenues en Silver et 301 laissées en quarantaine faute d’en-tête rectangulaire fiable. Ces statuts indiquent une décision de parsing, pas une certification statistique.

## Lots 2 à 5

| Lot | Thèmes | Fichiers bruts | Tables Silver | Lignes Silver |
|---|---|---:|---:|---:|
| 1 | CNSS et séries HCP | 80 | 23 | 3 636 |
| 2 | Financement, Finances_Publiques, Assurances | 73 | 21 | 8 959 |
| 3 | Entrepreneuriat, Immobilier, Construction, Consommation | 83 | 38 | 138 178 |
| 4 | Industrie, Agriculture, Tourisme, Commerce_Exterieur | 36 | 20 | 1 111 |
| 5 | Demographie, Education, Energie, Numerique, Transport_Logistique | 45 | 21 | 57 847 |

Les lignes Silver sont des tables sources structurées et isolées par fichier, feuille et SHA-256. Elles ne sont pas fusionnées entre unités, territoires, bases ou périodes. Les feuilles ambiguës restent en quarantaine; elles ne sont pas présentées comme nettoyées.

## Résultats HCP réutilisés et anomalies

Le run HCP antérieur a été réutilisé : 28 séries, 362 050 observations, 22 `CANDIDATE`, 6 `REVIEW` et 3 147 valeurs manquantes. Les six séries `REVIEW` ne sont pas admises en Silver. Le fichier `hcp_cell_status.csv` garde leur valeur brute et leur statut cellule par cellule (9 509 lignes de série).

- Les 3 147 cellules manquantes portent toutes le jeton brut `-`. Il est gardé comme marqueur explicite; son sens métier (indisponible, non applicable ou autre) n’est pas inféré.
- Six zéros de 2024 dans « Taux de chômage par sexe et région » sont marqués `REVIEW_ZERO_CONTRADICTS_SAME_HCP_DATASET`. Une autre série HCP donne 11,6 % pour les hommes et 19,4 % pour les femmes au niveau national. Aucun zéro n’est remplacé.
- Huit autres zéros dans l’ancienne série chômage par milieu, sexe et région restent `REVIEW_ZERO_CONTEXT_UNVERIFIED`; le découpage et la plausibilité ne sont pas établis.
- Le PIB annuel intitulé « aux prix courants », base 2007, indique dans sa feuille 647 532 à 1 152 806 millions de DH pour 2007–2020. Le conflit de métadonnées antérieurement signalé n’est pas résolu par une ressource locale sans ambiguïté; les 14 observations restent en revue.
- La série IPP industrielle, base 2010, conserve son tiret manquant et reste en revue. Les indices de prix à la production ne sont pas mélangés à l’IPC de consommation.
- L’indice de perception de la corruption (IPC) est rangé logiquement sous `Governance`, sans déplacement de la source brute. Les fichiers d’environnement international sont isolés sous leur propre catégorie logique lorsqu’ils sont structurables.
- Quatre cellules correspondant à des dates Excel dans les années 1900–1910 sont consignées dans le registre; leur représentation d’origine est préservée et aucun millésime n’est deviné.

Les quatre tables et les autres observations non numériques gardent leurs jetons `value_raw`; aucun remplissage n’a été fait. Les régions anciennes, les découpages modernes et les niveaux provinces/régions restent distincts.

## Résultats CNSS réutilisés

La consolidation CNSS conserve 316 observations : 290 `CANDIDATE`, 26 `REVIEW`. Six contrôles croisés passent; le contrôle de masse salariale 2021 reste en revue : régional −1 million MAD et sectoriel +1 million MAD par rapport au total publié de 169 731 millions MAD, tandis que le total national correspond. L’effet d’arrondi est plausible mais non prouvé; les valeurs originales sont conservées. Les trois anomalies d’agences demeurent aussi en revue. Les répartitions AMO par région et âge totalisent 2 983 708.

## Livrables

Rapports du run : `docs/jalon_02_audit_donnees/audit_exhaustif/20261204T171741Z/`

- `rapport.json` : synthèse machine, contrôles, totaux et empreintes brutes.
- `inventaire_fichiers.csv` et `inventaire_feuilles.csv` : inventaire exhaustif, statuts et motifs.
- `dictionnaire_colonnes.csv` : colonnes sources observées; les unités non établies sont indiquées `unknown`.
- `lineage_cellules.csv` : fichier, SHA-256, feuille, ligne/colonne, dataset/resource ID, URL source, valeur brute, valeur normalisée et statut cellule.
- `registre_anomalies.csv`, `doublons_sha256.csv`, `synthese_categories.csv` : anomalies, doublons de fichier exacts et synthèses par thème.
- `hcp_cell_status.csv` : valeurs et statuts détaillés des six séries HCP en revue.
- Silver : `data/processed/audit_silver/20261204T171741Z/`, tables UTF-8 structurées, isolées par thème logique, SHA source et feuille.

Le run HCP précédent est conservé dans `data/processed/lot1_hcp_candidate/20261204_174117/`; la consolidation CNSS est conservée dans `data/processed/lot1_cnss_consolidated/20261204_175519_621474/`. Les anciennes sorties n’ont pas été écrasées.

## Reproduction et validation

Depuis la racine `new-chat`, avec Python système disposant de `openpyxl` et `xlrd` :

```powershell
python scripts/resume_data_audit.py --audit
```

Chaque exécution crée un nouveau dossier horodaté; les tables sont déterministes pour une même empreinte source et sont partitionnées par SHA-256. Le contrôle du run confirme que les empreintes de tous les fichiers bruts sont identiques avant et après.

Tests ciblés exécutés :

```powershell
.venv\Scripts\python.exe -m pytest tests/test_resume_data_audit.py -q
```

Résultat : 3 tests réussis (normalisation sans imputation, reconnaissance d’une matrice annuelle avec titre, exclusion du manifeste de collecte). La validation métier finale reste limitée aux contrôles documentés CNSS/HCP; les 123 tables Silver n’ont pas toutes reçu une validation statistique ou une certification métier.
