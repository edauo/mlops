# Beyond Numbers — intégration des données de marché

## Résultat de l’audit

- Worktree : `C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-market`
- Branche : `feature/market-data`
- Commit de référence vérifié : `62f902353872dca5a92abfe45a4db5dcbf6f0e3f`
- Périmètre Raw : 43 ressources Excel (Entrepreneuriat 7, Immobilier 16, Consommation 20).
- Intégrité : 43/43 empreintes SHA-256 correspondent à `data/raw/download_manifest.csv`; les URL source de chaque ressource commencent par `https://data.gov.ma/`.
- Les fichiers Raw n’ont pas été modifiés. `app/data_pipeline/gold.py`, les migrations, l’assistant, Docker Compose et le registre Gold commun n’ont pas été modifiés. Aucun accès PostgreSQL ni build Gold global n’a été effectué.

Les sorties Silver, candidats Gold, exclusions, inventaires de feuilles et empreintes restent dans `data/processed/market_integration/` de ce worktree. Elles sont volumineuses et ignorées par Git dans ce dépôt. Les chemins complets sont indiqués ci-dessous.

| Domaine | Ressources vérifiées | Lignes Silver | Candidats Gold | Exclusions |
|---|---:|---:|---:|---:|
| Entrepreneuriat | 7 | 5 172 | 2 844 | 7 |
| Immobilier | 16 | 68 148 | 0 | 3 171 |
| Consommation | 20 | 1 542 | 1 542 | 0 |

Les nombres détaillés de feuilles, cellules, séries, périodes, unités et dimensions sont dans chaque `quality_report.json`. Les observations conservées en Silver avec statut `REVIEW` ne sont pas publiées dans les candidats Gold.

## Rapports par domaine

- [Rapport Entrepreneuriat](rapport_entrepreneuriat.md)
- [Rapport Immobilier](rapport_immobilier.md)
- [Rapport Consommation](rapport_consommation.md)

## Parseurs et tests

- `app/data_pipeline/parsers/entrepreneuriat.py`
- `app/data_pipeline/parsers/immobilier.py`
- `app/data_pipeline/parsers/consommation.py`
- `app/data_pipeline/parsers/_market_io.py` (I/O, empreintes et sérialisation; règles sémantiques maintenues dans chaque parseur)
- `tests/test_market_parsers.py`

Reproduire les exports et le manifeste consolidé depuis la racine `work-market` :

```powershell
python -m scripts.run_market_parsers
python -m unittest tests.test_market_parsers -v
```

## Contrat de raccordement Gold

`gold_candidates.csv` commence par les 14 colonnes de `gold.fact_observation`, puis ajoute le statut et la provenance spécialisée. `gold_dimensions.json` contient les lignes nécessaires pour les dimensions périodes, indicateurs, sources, géographies et catégories. Les candidats sont déjà limités aux observations dont l’unité et la fréquence peuvent être représentées sans hypothèse dans le contrat existant.

Procédure proposée pour l’intégration centrale :

1. Copier le répertoire d’un domaine depuis `data/processed/market_integration/<domaine>/` vers un emplacement versionné/gelé de l’intégration centrale, sans écraser ses Raw.
2. Vérifier les empreintes de `sha256_manifest.csv` contre les Raw correspondants de la centrale. Les chemins dans les CSV sont relatifs à la racine de ce worktree; remapper explicitement le préfixe si la racine centrale diffère.
3. Charger `gold_dimensions.json` dans les dimensions Gold avant les faits. Insérer ensuite `gold_candidates.csv` dans `gold.fact_observation` en ignorant les colonnes de provenance ajoutées après `source_locator`.
4. Avant publication, contrôler les UUID source, la couverture des clés étrangères, `UNIQUE(source_key, grain_key)`, les unités, l’absence de doublons et le nombre des candidats. Ne pas sommer les totaux et leurs composantes; `aggregation=non_additive` est conservé.
5. Ne traiter aucun enregistrement `REVIEW` comme un candidat Gold. Les données immobilières n’ont actuellement aucun candidat pour les raisons décrites dans son rapport.

Le candidat immobilier reste vide tant que l’unité des honoraires et l’intervalle semestriel OPCI ne sont pas pris en charge sans perte. Le candidat d’investissement projeté par province reste aussi en revue tant que le classeur ne déclare pas son unité.

## Artefacts et chemins exacts

Racine des artefacts : `C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-market\data\processed\market_integration`

Pour chacun des trois sous-répertoires `entrepreneuriat`, `immobilier` et `consommation` :

- `silver_observations.csv` — lignes normalisées et provenance cellule.
- `gold_candidates.csv` — faits conformes au contrat de faits Gold, avec colonnes de lineage en extension.
- `gold_dimensions.json` — dimensions référencées par les faits candidats.
- `excluded_observations.csv` — lignes ou ressources exclues et motifs.
- `sha256_manifest.csv` — empreintes Raw contrôlées contre le manifeste data.gov.ma.
- `quality_report.json` — inventaire exhaustif des feuilles et synthèse de qualité/séries.

Le manifeste consolidé des 43 ressources est `data/processed/market_integration/sha256_manifest.csv`; la synthèse des validations Gold locales est `data/processed/market_integration/global_quality_report.json`.

## État des changements et commit

Le commit final est réalisé uniquement sur `feature/market-data`, au-dessus du commit de référence. Les exports volumineux restent dans le worktree et ne sont pas ajoutés au commit.
