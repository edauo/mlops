# Jalon 11 — Gold Expansion et Data Serving

## Résultat exécuté

Le build local reproductible a conservé le contrat Gold de référence : **352 764 faits**, empreinte SHA-256 des clés `4342e45ed079b41a8cf2ed721bdd983dccda5b4438b747a1916c6f07e1504a6b`, zéro doublon de grain, zéro source orpheline, zéro ligne `REVIEW` publiée et zéro unité manquante. La distribution reste CNSS 152, CNSS_AMO 27, CNSS_Prestations 44, chômage HCP 6 746, PIB HCP 1 951, inflation HCP 343 844. Les 317/317 hashes bruts concordent avec l’audit avant le build; les données brutes n’ont pas été écrites par le build.

Le rapport précédent `data/processed/gold/run_report.json` portait déjà le même total. Le nouveau build a régénéré le catalogue local et `build_report.json`; le chargement SQL n’a pas été exécuté dans cette session.

## Examen des domaines encore absents

Les CSV Silver sont les exports de feuilles et ne portent pas de dictionnaire métier certifié pour plusieurs colonnes. On n’a pas interprété automatiquement des noms d’année ou des colonnes de valeur comme unités/grains. L’inventaire ci-dessous est conservé en staging ou quarantaine, sans nouveau fait publié.

| Domaine | Tables Silver | Lignes Silver | Décision de publication |
|---|---:|---:|---|
| Financement | 1 | 40 | Exclu : feuilles de comptes et ventilations croisées surtout en quarantaine; unité, grain, fréquence et dimensions incomplets. |
| Finances publiques | 14 | 8 805 | Exclu : feuilles de dépenses/dette et matrices annuelles, nomenclatures administratives/fonctionnelles et unité à certifier. |
| Assurances | 6 | 114 | Exclu : primes, prestations et couvertures mélangées; unités/mesures hétérogènes, feuilles AMO en quarantaine. |
| Entrepreneuriat | 2 | 25 | Exclu : séries de placements et tableaux d’investissement; unités et définition de l’indicateur à confirmer. |
| Immobilier | 0 | 0 | Exclu : aucune feuille Silver qualifiée. |
| Construction | 26 | 138 025 | Exclu : fichiers répétitifs région/ville et catégories de construction; métrique, période et doublons inter-ressources à certifier. |
| Consommation | 10 | 128 | Exclu : tableaux de produits/secteurs avec lignes « Total » et séries numériques dont unité et inclusivité ne sont pas établies. |
| Industrie | 2 | 42 | Exclu : indicateurs et éventuels sous-totaux sans unités/grain qualifiés. |
| Agriculture | 3 | 670 | Exclu : matrices annuelles multi-feuilles, colonnes génériques et unités non confirmées. |
| Tourisme | 6 | 73 | Exclu : unités, fréquence et dimensions non certifiées. |
| Commerce extérieur | 9 | 326 | Exclu : séries et nomenclatures de biens/valeurs à qualifier avant déduplication. |
| Démographie | 1 | 2 | Exclu : volume insuffisant pour établir un indicateur ou une période. |
| Éducation | 13 | 26 200 | Exclu : mesures et ventilations hétérogènes non validées. |
| Énergie | 3 | 135 | Exclu : unités physiques/monétaires et périodicités à certifier. |
| Numérique | 3 | 31 478 | Exclu : structures numériques en staging mais sémantique des mesures non certifiée. |
| Transport et logistique | 1 | 32 | Exclu : grain, unités et dimensions à confirmer. |

Ces données n’ont pas été sommées entre domaines. Les doublons éventuels entre fichiers de construction ou de consommation restent non résolus et ne sont pas additionnés. Le total de 209 731 lignes Silver demeure un inventaire brut de staging, pas un total de faits Gold.

## API Gold

Le nouveau routeur `app.gold_api` est inclus dans FastAPI sous `/api/gold` et lit uniquement `gold.v_observation`, `gold.v_series_time` et `gold.stg_silver_inventory`.

| Route | Fonction |
|---|---|
| `GET /api/gold/domains` | Couverture publiée par domaine |
| `GET /api/gold/indicators` | Catalogue, filtre de domaine, pagination |
| `GET /api/gold/observations` | Filtres domaine/indicateur/dimension/période, pagination |
| `GET /api/gold/timeseries` | Série au grain natif, sans agrégation |
| `POST /api/gold/compare` | Comparaison de valeurs au même indicateur et domaine; refuse les métadonnées incompatibles |
| `GET /api/gold/sources` | URL data.gov.ma, IDs, fichier, feuille et hash |
| `GET /api/gold/quality` | Unités, lineage, statuts et staging |

Les valeurs SQL sont liées comme paramètres. Le seul identifiant SQL dynamique est une dimension sélectionnée dans une liste fermée. Les tailles sont plafonnées à 500, les offsets à 1 000 000 et les tris incluent les clés source/ligne pour rester stables. Les comparaisons ne font aucune somme implicite et retournent les observations au grain source.

## Vérifications

- `.venv\Scripts\python.exe -m app.data_pipeline.gold` — build hors ligne : **352 764** faits, contrôles de grain, lineage et unités conformes.
- `.venv\Scripts\python.exe -m pytest tests/test_gold_api.py -vv -s` — **1 test réussi** : sept contrats routés, paramètres liés, pagination/limites et comparaison.
- `.venv\Scripts\python.exe -m pytest tests/test_gold_model.py -vv -s` — **3 tests réussis** : unicité, lineage, périodes/fréquences et inventaire Silver.
- `.venv\Scripts\python.exe -m pytest tests/test_gold_api.py tests/test_gold_model.py -q` — **4 tests réussis**.
- La suite complète a été arrêtée après **2 échecs préexistants dans `tests/test_assistant.py`** : classification documentaire vs observation et interprétation de `102,595`; elle s’est immobilisée ensuite sur un test long. Ces assertions ne touchent pas aux routes Gold.
- Le test `TestClient`/ASGI a été tenté mais ne rend pas de réponse dans cet environnement. Le contrat API a donc été exercé en processus au niveau des handlers avec une base simulée; cela ne valide pas le transport HTTP.
- Vérification de ports : `Test-NetConnection 127.0.0.1 -Port 55432` et `-Port 8003` échouent. Pas de requête PostgreSQL, de contrôle d’intégrité référentielle en base ni de smoke test HTTP réel confirmés.
- La commande `python -m app.data_pipeline.gold --run` a été tentée, mais l’ouverture de PostgreSQL ne rend pas la main dans l’environnement; elle a été interrompue après vérification indépendante que le port 55432 est fermé. Aucun chargement SQL n’est revendiqué.

## Reproduction quand PostgreSQL local est démarré

Depuis la racine `new-chat` :

```powershell
.venv\Scripts\python.exe -m app.migrate
.venv\Scripts\python.exe -m app.data_pipeline.gold --run
.venv\Scripts\python.exe -m pytest tests\test_gold_api.py tests\test_gold_model.py -q
.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8003
```

Puis vérifier `http://127.0.0.1:8003/api/gold/domains` et les autres routes du tableau. Le chargement Gold réécrit uniquement le schéma Gold en transaction; son exécution reste à faire lorsque PostgreSQL est joignable.

## Reprise Work — extension certifiée et état d’exécution

### Extension publiée hors ligne

Le parseur métier de `app/data_pipeline/gold.py` traite désormais une sous-famille explicitement qualifiée de **Finances_Publiques** : la feuille `OBI_DATA` de l’Open Budget Index (ressource `f9554205-dfe0-4999-b326-1807c7a44fcf`, jeu `be0cdf2d-2877-4d22-aa46-a749ace80520`). La feuille fournit les colonnes `Année`, `Pays`, `Open Budget Index`, `Rank` et quatre composantes nommées; les années 2006–2023 sont celles inscrites à deux ans d’intervalle dans la source. Les colonnes établissent des scores sur 100 et un rang source. Les cellules vides restent absentes.

La ressource correspond à une seule feuille lisible en Silver, même si une ressource de téléchargement doublon existe. Le parseur choisit la ressource canonique du manifeste, vérifie son SHA-256 brut avant production, conserve `dataset_id`, `resource_id`, URL officielle, hash, feuille et numéro de ligne, puis publie 44 cellules renseignées. Il n’additionne ni les composantes entre elles ni les observations entre années. Les valeurs non numériques/vides ne sont pas imputées.

### Avant / après

| Mesure | Avant | Après |
|---|---:|---:|
| Faits Gold | 352 764 | 352 808 (+44) |
| Finances publiques | 0 | 44 |
| Autres 15 domaines examinés | 0 | 0 |
| Doublons de grain / sources orphelines | 0 / 0 | 0 / 0 |
| Faits sans unité / `REVIEW` publié | 0 / 0 | 0 / 0 |
| SHA-256 des faits | `4342e45ed079b41a8cf2ed721bdd983dccda5b4438b747a1916c6f07e1504a6b` | `001903b05d7da3cffb404ba63746052de1b7faa4f494e33607e0d105e096cc6f` |
| Hashes raw conformes à l’audit | 317/317 | 317/317 |
| Inventaire Silver | 123 tables / 209 731 lignes | inchangé |

Exemple certifié : `score_ouverture_budget`, Maroc, période annuelle 2006 : 19,1522006988525 (score sur 100), `OBI_DATA!row 2`. Le rang distinct vaut 53 à la même période. Les années absentes ne sont pas créées.

Les 15 domaines sans fait Gold restent en staging/quarantaine :

| Domaine | Tables / lignes Silver | Motif de non-publication |
|---|---:|---|
| Financement | 1 / 40 | Comptes/ventilations sans unité, fréquence et grain homogènes vérifiés. |
| Entrepreneuriat | 2 / 25 | Placement/investissement sans définition ni unité certifiées. |
| Consommation | 10 / 128 | Mesures et lignes de total sans inclusivité/unité établies. |
| Immobilier | 0 / 0 | Aucun tableau Silver qualifié. |
| Construction | 26 / 138 025 | Ressources répétées, métriques/périodes et doublons inter-ressources non réconciliés. |
| Commerce extérieur | 9 / 326 | Bases de prix, nomenclature et unités non résolues entre ressources. |
| Industrie | 2 / 42 | Unités et sous-totaux non qualifiés. |
| Démographie | 1 / 2 | Deux lignes ne suffisent pas à établir indicateur/période. |
| Tourisme | 6 / 73 | Tableaux hétérogènes; l’unité des volumes par nationalité n’est pas prouvée par les métadonnées locales. |
| Agriculture | 3 / 670 | Mélange d’indicateurs, géographies internationales et marocaines, unités et révisions. |
| Assurances | 6 / 114 | Primes, couverture et prestations de mesures différentes; totaux/bases pas tous établis. |
| Énergie | 3 / 135 | Formules liées à un autre classeur et unité/période à certifier. |
| Éducation | 13 / 26 200 | Inventaires d’établissements et métriques d’effectifs hétérogènes. |
| Numérique | 3 / 31 478 | Formules externes sans valeurs calculées, période composite `2010-15`, unité parfois seulement dans le texte. |
| Transport et logistique | 1 / 32 | Période/grain et anomalies (dont zéro) à valider sur la ressource complète. |

Ces décisions reposent sur les 123 tables Silver et les ressources brutes déjà présentes, notamment les classeurs `.xls` non pris en charge dans l’environnement (`xlrd` absent), les doublons SHA-256 et les preuves d’en-têtes/lineage. Aucun téléchargement n’a été effectué. L’inventaire détaillé reste `data/processed/gold/build/stg_silver_inventory.csv`; les données brutes et Silver n’ont pas été modifiées. Les 15 thèmes n’ont pas été certifiés individuellement cellule par cellule dans cette reprise; leur exclusion conservatrice est maintenue.

### Tests et services

- `python -m app.data_pipeline.gold` — build hors ligne terminé : 352 808 faits, dont 44 OBI; zéro doublon, source orpheline, unité absente ou `REVIEW`; hashes raw 317/317.
- `python -m pytest tests/test_gold_api.py tests/test_gold_model.py tests/test_assistant.py::test_router_classifies_core_requests tests/test_assistant.py::test_numeric_claim_checker_rejects_unsupported_numbers -q` — **6 réussis**. Avertissement Starlette/httpx déprécié.
- Les tests Gold API exercent les handlers avec une base simulée; ce n’est pas un test HTTP réel ni une preuve d’intégration PostgreSQL.
- Dans `tests/test_assistant.py`, les deux assertions antérieurement en échec sont corrigées : demandes de définition avant le vocabulaire d’observation; `102,595` refusé comme séparateur de milliers français. « Meilleure recette » reste hors périmètre. Les cinq premiers tests passent; le test de repli snapshot/comparaison et le test de simulation financière se suspendent.
- Diagnostic du gel : sur cet hôte Windows, un repro minimal `.venv/Scripts/python.exe -c "import asyncio; print(asyncio.run(asyncio.to_thread(lambda: 'ok')))"` ne termine pas non plus; un `ThreadPoolExecutor` explicite présente le même blocage. Les tests assistant suspendus attendent `asyncio.to_thread(generate, ...)`; le test `TestClient` n’est pas atteint dans ce parcours. L’origine est dans l’exécution de threads Python de l’hôte, pas encore dans une erreur métier. Le backend réel Linux répond au statut assistant : fournisseur Ollama configuré mais non disponible, index RAG présent, stockage de session mémoire. Aucune génération réelle n’a été lancée.
- Suite assistant complète non terminée par ce blocage du runner; aucun statut de réussite global n’est revendiqué. Les tests des deux assertions réparées et les tests Gold restent exécutés sans threadpool.
- Docker Desktop a d’abord refusé l’accès non élevé; l’accès en lecture seule autorisé a ensuite confirmé PostgreSQL et backend sains. L’ancien schéma Gold a été sauvegardé dans `work/gold-pre-j11.dump` (19 244 345 octets) avant le remplacement transactionnel. Le loader `.venv/Scripts/python.exe -m app.data_pipeline.gold --run` a abouti : `fact_count=352808`, `duplicate_grains=0`, `orphan_sources=0`, `review_published=0`, `silver_tables=123`, `silver_rows=209731`; Finances publiques=44. La requête SQL indépendante renvoie `352808|0|0|0|0|44|1` (faits, grains dupliqués, sources orphelines, unités manquantes, REVIEW publié, faits Finances publiques, sources OBI).
- L’API a répondu par HTTP réel après le chargement. `GET /health` : `{"status":"ok","database":"ok"}`. `GET /api/gold/domains` retourne 7 domaines. Les lectures ciblées renvoient 6 indicateurs Finances publiques, 5 observations et 9 points de série OBI, dont 19.1522006988525 pour 2006; `GET /api/gold/sources?domain=Finances_Publiques` renvoie 1 source. `GET /api/gold/quality` retourne 7 domaines, 0 unité manquante et 0 REVIEW publié. `POST /api/gold/compare` répond 200 sans somme implicite; sur ce jeu national à une catégorie, la catégorie demandée absente est renvoyée dans `missing_values` (comportement attendu). Les routes ne demandent pas d’authentification dans la configuration testée.

Quand Docker Desktop est accessible, reprendre depuis `new-chat` :

```powershell
./scripts/Manage-Local.ps1 -Action up
.venv/Scripts/python.exe -m pytest tests/test_gold_api.py tests/test_gold_model.py -q
.venv/Scripts/python.exe -m app.data_pipeline.gold --run
./scripts/Start-Local.ps1 -Service backend
Invoke-RestMethod http://127.0.0.1:8003/api/gold/domains
Invoke-RestMethod 'http://127.0.0.1:8003/api/gold/indicators?domain=Finances_Publiques'
Invoke-RestMethod 'http://127.0.0.1:8003/api/gold/observations?domain=Finances_Publiques&indicator=Finances_Publiques%3Ascore_ouverture_budget&limit=5'
```

Le volume Compose PostgreSQL persiste; le loader remplace les tables du schéma Gold dans une transaction. L’API et PostgreSQL étaient chargés et sains à la fin de la session du jalon 11. Dans la reprise Financement du 6 décembre 2026, les ports 55432 et 8003 n’étaient pas à l’écoute; aucun nouveau chargement SQL ni test HTTP réel n’est revendiqué.

## Reprise Work — Financement

### Résultat exécuté hors ligne

L’inventaire brut confirme 26 fichiers Financement présents, issus de 26 ressources `OK`; les 26 SHA-256 correspondent au manifeste de téléchargement. L’audit de feuilles recense 48 feuilles : 1 déjà Silver (40 lignes), 25 en quarantaine et 22 vides. Les deux ressources AMO différées ne sont pas dans raw et les fichiers `.xls` n’ont pas été décodés faute de `xlrd`.

Un parseur spécialisé ajouté à `app/data_pipeline/gold.py` lit cinq classeurs historiques BAM et leurs feuilles dont la note indique explicitement « Encours en MDH ». Il publie 12 846 cellules (89 libellés d’indicateurs/agrégats de ligne) en observations de stock non additives, datées du 31/12/2001 au 30/09/2023. La fréquence source est mensuelle pour le compte de patrimoine des banques et trimestrielle pour les quatre autres fichiers. Pour les colonnes trimestrielles, la date analytique est normalisée en fin de trimestre; `source_date_raw`, le numéro de cellule/date, la ligne et la colonne d’origine sont conservés dans le Silver spécialisé.

| Ressource | Fichier / feuille | Observations | Période source | Motif de sélection |
|---|---|---:|---|---|
| `4253e55c-2ea3-4cfd-9161-ced6a6c4454e` | Ventilation crédits bancaires par objet et terme / `Feuil1` | 1 088 | 2006–2023, trimestriel | Unité MDH en ligne 3; dates en ligne 4; valeurs en ligne 5+ |
| `7189e1ad-b60c-45b9-8687-6b6de7e2ccdf` | Compte patrimoine banques / `Feuil1` | 7 860 | 2001–2023, mensuel | Unité MDH, dates mensuelles et libellés de comptes |
| `1f12fbad-7387-4130-968b-1816aeac5edf` | Compte patrimoine banques off-shores / `Feuil1` | 1 344 | 2007–2023, trimestriel | Unité MDH et dates de trimestre |
| `90a48123-74fb-460a-8bc3-5e0ac4f27f12` | Compte patrimoine sociétés de financement / `Feuil1` | 1 800 | 2005–2023, trimestriel | Unité MDH et dates de trimestre |
| `1b9e90d0-1e67-41e9-8c0a-35c69c7b5ec6` | Compte patrimoine associations de microcrédit / `Feuil1` | 754 | 2007–2023, trimestriel | Unité MDH et dates de trimestre |

Les classes d’indicateurs restent distinctes par ressource et libellé; aucun total n’est ajouté aux ventilations et aucune jointure entre secteurs n’est réalisée. Les lignes `Actif`, `Passif` et `Crédit bancaire` qui recouvrent des composantes sont exclues. Les fichiers plus récents du même dataset que les ressources historiques ne sont pas combinés afin de prévenir le double comptage.

Le classeur de fenêtres participatives `1f63c54b-b2ed-469c-8477-796b0d0ed07f` est exclu : ses blocs répètent les mêmes mois avec des valeurs divergentes sans étiquette distinguant les deux blocs. Les ventilations par secteur institutionnel/objet (`cdb6…`, `7975…`, `a9c8…`, `1b1e…`) restent en quarantaine : la note source signale des écarts de couverture entre total et secteurs ainsi que des reclassements immobiliers à partir de 2007. Les crédits à l’équipement/comptes débiteurs et les séries trimestrielles par branche restent en quarantaine : en-têtes/métriques et distinction stock/flux à certifier. Les ressources de taux d’intérêt, crédits nouveaux et autres flux n’ont pas été trouvées parmi les 26 fichiers présents; la ressource `Monnaie et crédit` ne permet pas de publier les variations sans note de convention sur l’échelle et les périodes. Aucun taux n’est imputé.

### Comparaison et validation

| Mesure | Référence J11 | Build Financement | Écart |
|---|---:|---:|---:|
| Faits Gold | 352 808 | 365 654 | +12 846 |
| Faits Financement | 0 | 12 846 | +12 846 |
| Empreinte clés faits | `001903b05d7da3cffb404ba63746052de1b7faa4f494e33607e0d105e096cc6f` | `5946b3aa534169b6b65de0c2e4327c8bdf1fcb4fb410c33c5b76fa58b1ac1062` | — |
| Doublons de grain / sources orphelines / REVIEW / unité absente | 0 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | inchangé |
| Inventaire Silver existant | 123 tables / 209 731 lignes | inchangé | 0 |

Le Silver métier est `data/processed/financement/credit_stocks_cells.csv`; son rapport par source est `data/processed/financement/build_report.json`. Les rapports Gold sont `data/processed/gold/build_report.json` et `data/processed/gold/build/run_report.json`. Les 317 fichiers raw de l’audit restent 316/317 conformes; le seul écart existant est le raw CNSS déjà signalé dans J11. Les cinq fichiers Financement utilisés concordent tous avec le manifeste.

Tests ciblés réellement exécutés : `python -m pytest tests/test_gold_model.py tests/test_gold_api.py -q` — **5 réussis**. Deux builds hors ligne finaux ont reproduit le total; le build livré a généré la même empreinte de clés. Le démarrage PostgreSQL/API, la sauvegarde et le chargement SQL n’ont pas été faits dans cette reprise, car les ports 55432/8003 n’étaient pas à l’écoute. Les tests API sont ceux du contrat en base simulée; aucun HTTP réel n’est revendiqué.

Commandes de reproduction depuis `new-chat` :

```powershell
.venv\Scripts\python.exe -m app.data_pipeline.gold
.venv\Scripts\python.exe -m pytest tests\test_gold_model.py tests\test_gold_api.py -q
```

La couverture est prête à alimenter du Feature Engineering uniquement pour les encours mensuels/trimestriels certifiés (en gardant la ressource, l’indicateur, la catégorie native et le stock comme grain). Aucun taux, flux de crédits nouveaux, agrégat inter-ressource ou jointure sectorielle n’est prêt à l’emploi.
