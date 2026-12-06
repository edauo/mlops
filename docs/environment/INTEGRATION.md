# Beyond Numbers — environnement socio-économique

## Worktree et inventaire

Travail réalisé dans `work-environment`, branche `feature/environment-data`, depuis le commit `62f9023`. Dossiers Raw constatés (noms exacts) et nombre de fichiers tabulaires :

| Domaine | Dossier Raw | Fichiers |
|---|---|---:|
| Assurances | `Assurances` | 11 |
| Démographie | `Demographie` | 1 |
| Éducation | `Education` | 30 |
| Énergie | `Energie` | 4 |
| Numérique | `Numerique` | 7 |
| Transport et logistique | `Transport_Logistique` | 3 |

L'inventaire technique complet, empreintes, URL de catalogue, feuilles, dimensions, décisions et plages temporelles est produit dans `data/processed/environment/<domaine>/manifest.json` et `report.md`. Les copies légères destinées au commit sont dans [`manifests/`](manifests/) et [`reports/`](reports/). Les fichiers locaux sont appariés par ResourceID à `data/raw/download_manifest.csv`; SHA-256 doit correspondre, et les URL doivent rester sur HTTPS `data.gov.ma`. Aucun autre domaine ni source externe n'est consulté.

## Résultats et potentiel analytique

Les sorties par domaine sont `silver.csv` (toutes les observations retenues, y compris les lignes en revue), `gold_candidates.csv` (lignes candidates au contrat Gold actuel), `manifest.json` et `report.md`.

| Domaine | Indicateurs et dimensions conservés | Potentiel prédictif | Réserves |
|---|---|---|---|
| Assurances | Chiffre d'affaires et parts vie/non-vie (2005–2009); primes, charges et prestations vie/non-vie par branche (2022–2024); taux de couverture des salariés par sexe (2011–2025) | Couverture et dépenses d'assurance comme covariables agrégées; séries trop courtes pour prévoir finement par branche | Les exercices 2015/16–2019/20 restent `REVIEW`; AMO est séparée des indicateurs de marché; unité million MAD issue des libellés |
| Démographie | Taux national de couverture AMO (2012–2024), conversion de fraction vers pourcentage | Proxy de formalisation et de protection sociale | Un seul indicateur national, aucune population absolue ni ventilation régionale dans le dossier |
| Éducation | Effectifs par université, établissement et ville, année académique 2023/2024 | Effectifs étudiants et implantation comme indicateurs de capital humain | Classés `REVIEW`: la période académique ne correspond pas à une période annuelle Gold; les listes d'établissements de 2014 ne mesurent pas une activité actuelle |
| Énergie | Séries nationales 2005–2013 de production, importation, consommation, dépendance énergétique, électricité et eau; unités d'origine conservées | Production, consommation ou parts énergétiques comme variables de coût et d'activité | Les moyennes pluriannuelles et exercices académiques ne sont pas annualisés; couverture hétérogène et ancienne |
| Numérique | Parc Internet et pénétration trimestriels (2006–2026); bande passante (2006–2025); ARPM et facture Internet trimestriels (2010–2026); QoS (2017–2025); abonnements (2016–2020) | Accès numérique, prix, qualité et intensité d'usage comme facteurs d'infrastructure et d'adoption | Aucune granularité régionale certifiée; 108 valeurs restent en revue pour unité absente; mesures fractionnaires converties en pourcentage et conservées dans `value_raw` |
| Transport et logistique | Indicateurs nationaux de réseau routier, autoroutes, parc et trafic avec unités explicites (principalement 2005–2010) | Connectivité et infrastructures comme variables de contexte | Série courte et ancienne; fichier de trafic voix/SMS placé sous ce dossier exclu comme erreur de classement |

Les séries candidates sont à utiliser comme covariables retardées après contrôle de fréquence, de disponibilité à la date de prédiction et de stabilité des définitions. Les petits échantillons ne justifient pas seuls un modèle de prévision. Éviter d'agréger les taux, stocks, indices et flux ensemble.

## Raccordement au modèle Gold

1. Examiner le `manifest.json` et le `report.md` du domaine ciblé, puis valider les décisions `CANDIDATE`, `REVIEW` et `EXCLUDED` avec le propriétaire métier.
2. Lire `gold_candidates.csv`; son vocabulaire reprend `period`, `frequency`, `value`, `unit`, `indicator`, `status`, dimensions, `resource_id`, `dataset_id`, `source_url`, `source_file`, `source_sheet`, `source_row` et `source_cell` attendu autour de `gold.py`.
3. Dans une intégration centrale ultérieure, appeler les parseurs de `app/data_pipeline/parsers/` avant la matérialisation Gold et convertir les dimensions JSON en catégories ou dimensions Gold. Garder les domaines dans leurs codes distincts et les identités d'indicateur distinctes.
4. Reporter `source_cell` dans le localisateur de provenance Gold. Utiliser `source_sha256` avec `resource_id` pour l'identité de source. Ne pas additionner des totaux de ligne et leurs composantes.
5. Ne raccorder aucune ligne `REVIEW`; pour l'éducation, définir d'abord une représentation du calendrier académique dans le modèle central. Les exclusions sont conservées dans les manifestes.
6. Exécuter les tests ciblés avant toute intégration centrale. Aucun changement de `gold.py`, migration, API, PostgreSQL, DVC ou Docker n'est requis pour ces livrables.

Commande locale, exécutée depuis ce worktree :

```powershell
python -m app.data_pipeline.environment --domain all
python -m unittest discover -s tests -p 'test_environment_parsers.py' -v
```

Un seul domaine peut être relancé avec `--domain Assurances`, `Demographie`, `Education`, `Energie`, `Numerique` ou `Transport_Logistique`. Le parseur impose le chemin du worktree courant pour empêcher la lecture/écriture dans les autres branches.

## Limites de raccordement

Les candidats sont des fichiers d'échange à grain source, pas une publication Gold. Le modèle Gold courant devra décider comment encoder les catégories multidimensionnelles et les périodes académiques. La présence d'une URL officielle de catalogue et d'une empreinte qui correspond au manifeste local certifie la filiation enregistrée par le projet, sans prouver à elle seule que le fichier Raw a été retéléchargé pendant ce lot.
