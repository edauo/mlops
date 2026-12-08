# Rapport Jalon 12B — Certification et consolidation Gold

Date de reconstruction : 8 décembre 2026  
Branche : `integration/j12-consolidation`  
Commit parent : `f79cfec`

## Résultat

Le Gold Builder intègre désormais les livraisons Market, Construction, Sector et Environment par des adaptateurs spécialisés. Les dimensions natives sont conservées dans les clés géographiques, sectorielles et catégorielles. La construction reste locale et déterministe ; aucune écriture PostgreSQL n'a été demandée.

| Mesure | Résultat |
|---|---:|
| Faits Gold de référence | 365 654 |
| Lignes candidates `CANDIDATE` examinées | 467 817 |
| Candidats certifiés et intégrés | 467 817 |
| Candidats rejetés | 0 |
| Candidats `REVIEW` exclus | 2 290 |
| Faits Gold finaux | 833 471 |
| Indicateurs | 588 |
| Séries (domaine, indicateur et dimensions) | 41 721 |
| Ressources dans `dim_source` | 127 |
| Séries géographiques | 47 |
| Secteurs | 54 |
| Catégories | 30 596 |
| Périodes distinctes | 643 |

Le registre comporte 470 107 lignes : les 467 817 candidats, tous acceptés après validation, et les 2 290 lignes `REVIEW`, conservées en quarantaine. Il est disponible dans [certification_register.csv.gz](certification_register.csv.gz). Chaque ligne porte le fichier de livraison, la ligne candidate, l'identité source, la cellule ou le localisateur, l'indicateur, la période, l'unité, la valeur, le statut source, la décision et ses motifs éventuels.

## Couverture par domaine

| Domaine | Faits publiés |
|---|---:|
| Construction | 457 568 |
| Immobilier | 0 |
| Entrepreneuriat | 2 844 |
| Consommation | 1 542 |
| Industrie | 163 |
| Agriculture | 906 |
| Commerce extérieur | 1 954 |
| Tourisme | 541 |
| Assurances | 253 |
| Démographie | 13 |
| Énergie | 566 |
| Numérique | 1 413 |
| Transport et logistique | 54 |
| Éducation | 0 |

Éducation n'est pas déclarée publiée : sa livraison n'a aucune observation candidate certifiée. Immobilier n'a pas non plus d'observation candidate Gold.

Les candidats certifiés couvrent 88 ressources distinctes rattachées aux livraisons spécialisées. Les sources économiques déclarées sont des URLs `https://data.gov.ma/`. La période Gold globale va du 31 décembre 2001 au 30 septembre 2026 ; le modèle contient 472 périodes mensuelles, 149 trimestrielles et 22 annuelles.

## Certification et adaptation

Les adaptateurs prennent en charge quatre contrats :

- **Market** : clés natives de faits et dimensions, plus le manifeste SHA-256 propre à la livraison.
- **Construction** : candidat CSV compressé, champs de localisation et de bâtiment, attributs de poste/activité/produit, et manifeste de provenance.
- **Sector** : clés Gold, périodes `period_key`, indicateurs `indicator_key`, localisateurs source, et jointure de `provenance_manifest.csv` par ressource.
- **Environment** : indicateurs codés, JSON de dimensions, type de mesure, additivité et provenance par cellule.

Pour chaque ligne candidate, le build vérifie le statut, l'identité de ressource/dataset, l'URL officielle, le chemin Raw local, le SHA-256 Raw, la cellule ou le localisateur, le libellé d'indicateur, l'unité, la valeur numérique finie et la compatibilité période/fréquence. Le builder conserve la valeur d'origine et n'agrège pas les observations. Il reprend les catégories/dimensions décrites par les parseurs et maintient les lignes `REVIEW` hors faits publiés.

Les 2 290 lignes `REVIEW` proviennent de Sector : Agriculture 1 458, Commerce extérieur 526, Industrie 222 et Tourisme 84. Elles restent dans le registre sans promotion. Les candidats d'Éducation et d'Immobilier sont à zéro ; aucun fait n'a été ajouté pour ces domaines.

## Contrôles du snapshot

| Contrôle | Résultat |
|---|---:|
| Doublons `(source_key, grain_key)` | 0 |
| Sources orphelines | 0 |
| Indicateurs orphelins | 0 |
| Périodes orphelines | 0 |
| Géographies orphelines | 0 |
| Secteurs orphelins | 0 |
| Catégories orphelines | 0 |
| Unités manquantes | 0 |
| Observations `REVIEW` publiées | 0 |
| Conflits de grain après adaptation | 0 |

Le Gold de référence de 365 654 faits reste le préfixe logique du build : l'adaptateur est ajouté après la construction des faits existants et ne remplace pas leurs identifiants. La non-régression du nombre et l'unicité du grain ont été vérifiées dans `tests/test_gold_model.py`.

## Empreintes

Les empreintes suivantes portent sur le build final :

- SHA-256 de `fact_observation.csv` : `6a20161747af5f23d32870795bd49bcdbd60fdb9b1693d8c70512e6b56504941`
- SHA-256 trié des clés de faits : `895bda92282407519d588326235535a1d09dcd5e4cf171a086c2f87307c5673c`
- SHA-256 combiné des Raw/Silver de référence et livraisons candidates/manifeste : `1f8b9dc99299bc7123709cc9222d10043851778d55c6726ce7403e0d11b68dec`

## Tests et compatibilité Assistant V2

Les quatre suites de parseurs et les tests Gold/API ont été lancés avec l'interpréteur Python indiqué ci-dessous : **21 passed, 12 subtests passed, 3 warnings, en 265,99 secondes**. Les trois avertissements signalent des classeurs XLSX sans style par défaut dans `openpyxl`.

Le smoke test réel de `GoldSnapshot` a chargé les 833 471 faits et vérifié les comptes déterministes des treize domaines demandés. Immobilier retourne zéro fait et n'est pas présent dans le catalogue ; Éducation n'est pas déclarée candidate. Le lecteur conserve ses dimensions, ses sources, ses indicateurs et ses faits. Les requêtes d'observations par région/secteur restent bornées aux dimensions correspondantes. Aucun chargement PostgreSQL n'a été exécuté. Le benchmark LLM réel, le chargement PostgreSQL et l'actualisation finale DVC sont reportés au Jalon 12C.

## Reconstruction exacte

Depuis PowerShell, à la racine du worktree `work-integration` :

```powershell
$python = "C:\Users\mouad\Documents\ChatGPT\Projet mlops\new-chat\.venv\Scripts\python.exe"
$deps = "C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-integration\work\python-deps"
$env:PYTHONPATH = $deps
& $python -m app.data_pipeline.gold
```

Cette commande reconstruit hors ligne `data/processed/gold/build/`, écrit le registre de certification et les rapports de couverture. Elle ne charge pas PostgreSQL. Ne pas ajouter `--run` dans ce jalon.

Rejouer les tests de parseurs et Gold :

```powershell
$env:PYTHONPATH = $deps
& $python -m pytest tests\test_construction_parser.py tests\test_environment_parsers.py tests\test_market_parsers.py tests\test_sector_parsers.py tests\test_gold_model.py tests\test_gold_api.py -q
```

## Limites et suite

- Le snapshot n'est pas publié dans PostgreSQL ; l'assistant bascule sur le lecteur Gold local.
- Aucun benchmark LLM réel ni actualisation DVC finale n'est inclus.
- La comparaison avec des API externes n'est pas effectuée ; les sources et ressources sont limitées à `data.gov.ma`.
- Certaines dimensions natives sont portées dans la dimension catégorielle sous une représentation source-spécifique. Un dictionnaire analytique plus sémantique peut être fait sans réécrire la provenance, dans un jalon séparé.
- Les données Raw et les artefacts originaux des livraisons n'ont pas été modifiés.
