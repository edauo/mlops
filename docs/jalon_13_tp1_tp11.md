# Beyond Numbers — construction du parcours MLOps TP1–TP11

## Périmètre

Ce parcours appartient à `feature/mlops-infrastructure`. Les modèles économiques et leurs résultats sont produits dans les worktrees de domaine; cette branche fournit les contrats, le suivi, l'orchestration et le déploiement. Elle ne modifie ni le Gold canonique, ni PostgreSQL, ni l'assistant IA. Les seules sources économiques restent les instantanés Gold certifiés issus de `data.gov.ma`.

Les intitulés exacts ci-dessous ont été vérifiés dans les supports TP1–TP11. Les exercices de cours portent parfois sur une classification de fraude synthétique; Beyond Numbers ne réutilise pas ces données comme résultat économique. Toute démonstration de ces outils doit s'appuyer sur un dataset dérivé du Gold certifié `data.gov.ma`, avec split temporel. Si le dataset réel ne permet pas le cas d'usage demandé, on documente le blocage au lieu de fabriquer une métrique.

## Cartographie de construction

| TP | Concepts à démontrer | Composants Beyond Numbers | État vérifiable |
|---|---|---|---|
| 1 | Découvrir la boîte à outils MLOps | MLflow, DVC, Git, environnement épinglé et scripts reproductibles | Bases séparées et verrou de dépendances présents; démonstration économique complète encore à assembler |
| 2 | Mettre en œuvre un pipeline MLOps simple | Pipeline paramétré, gate qualité, artefacts contrôlés | CLI/DVC/Prefect de faisabilité présents; gate sans entraînement par conception |
| 3 | Enregistrer modèles et artefacts dans MLflow | Signature, environnement, artefacts d'évaluation, registre/alias | Tracking faisabilité déjà présent; packaging de champion approuvé préparé, aucun champion économique promu |
| 4 | Versionner données et expérimentations avec DVC | Datasets dérivés, pipeline et expériences | Snapshot certifié DVC; versions de jeux dérivés produites par les worktrees |
| 5 | Explorer les plateformes AutoML et low-code | Runner FLAML borné plus exports train/validation/test réutilisables par Orange/KNIME | Runner préparé (1 job, 60 s, arbres sklearn); FLAML, Orange et KNIME absents, aucune comparaison exécutée |
| 6 | Créer et déployer un modèle via une plateforme AutoML | Runner borné H2O AutoML, MLflow, évaluation test tenue à l'écart | Runner préparé (1 thread, 3 Go RAM, 5 modèles max., 90 s); H2O absent, aucun entraînement exécuté |
| 7 | Automatiser les workflows MLOps | Planification, contrôle qualité, alerte panne; Prefect dans le projet | Gate Prefect existant avec retries bornés; orchestration de campagne et scénario de panne à démontrer |
| 8 | Appliquer des techniques XAI | `app/mlops/explainability.py`: coefficients Ridge et importance par permutation sur fold chronologique tenu à l'écart | Helpers et tests reproductibles présents; PDP/ICE, SHAP/LIME et contrefactuels restent à faire uniquement si les features et modèles rendent ces outils valides |
| 9 | Conteneuriser un modèle avec Docker et le déployer sur Kubernetes | Image locale, limites, probes, service interne | Dockerfile et manifeste ajoutés; exécution réelle du daemon/cluster pas encore prouvée |
| 10 | Construire, déployer et sécuriser l'API REST du modèle | Schéma, authentification, limites, erreurs, readiness | Service isolé ajouté; logique de sécurité et validation unitaire passent; contrat HTTP end-to-end reste à valider |
| 11 | Applications web et mobile pour le modèle | Client applicatif, consommation API, latence/erreurs | L'interface actuelle affiche l'état de faisabilité; intégration du client de prévision et mesure en service à finir après promotion |

## Contrat d'inférence

Le service autonome n'importe pas PostgreSQL, les outils de pipeline de données ou les routes de l'assistant. Il lit uniquement un paquet modèle installé sous `MEI_ML_MODEL_DIR` (chemin relatif par défaut `outputs/mlops/production`). Le paquet comporte `model.joblib`, `signature.json`, `input_example.json`, `model_card.md`, `environment.txt` et `manifest.json`. Le manifeste doit déclarer `promotion_status: approved`, le SHA-256 exact de l'artefact, le commit Git, DVC, les empreintes du dataset/rapport, le run MLflow, les périodes train/test disjointes, la machine, les hyperparamètres et la preuve de promotion. La signature déclare la série, l'unité, la fréquence, les champs de la requête et la sortie `predictions`. Le modèle est chargé seulement depuis un paquet de provenance contrôlée : Joblib est basé sur pickle et n'est pas sûr pour un fichier arbitraire.

La requête limite l'historique à 240 points, l'horizon à 12, refuse les valeurs non finies, les périodes dupliquées ou désordonnées, les calendriers discontinus, les périodes futures dans l'historique et les versions de modèle indisponibles. Les réponses ne contiennent que des prévisions calculées par le modèle réellement chargé. La route `/api/ml/ready` renvoie 503 tant que le modèle approuvé ou la clé API manque. La clé est `MEI_ML_API_KEY`; elle ne doit jamais être placée dans le dépôt ni dans la page Streamlit.

Les retours 401/409/422/500 sont distincts. Les détails internes du modèle ne sont pas renvoyés. Le service autonome n'expose aucun endpoint de chargement de modèle ni d'upload d'artefact.

## Contrôle de dérive

`population_stability_index(reference, current)` produit des résumés numériques de deux fenêtres et un PSI avec seuil documenté (défaut 0,20). Il s'agit uniquement d'un indicateur de changement de distribution d'entrée. Sans observation ultérieure de la cible, il ne mesure ni erreur, ni précision, ni dégradation du modèle. Les anomalies ne reçoivent aucune métrique supervisée sans labels validés.

Pour le TP8, les coefficients Ridge sont lus dans l'espace des features réellement ajustées et explicitement déclarés non causaux. L'importance par permutation calcule l'augmentation de MAE sur un fold chronologique hors échantillon avec seed et répétitions fixés. Les lags corrélés peuvent se partager l'importance. SHAP/LIME, PDP/ICE et contrefactuels ne sont pas ajoutés automatiquement : il faut vérifier leur validité pour une prévision temporelle, sinon un rapport explicatif descriptif est préféré.

## Préparation AutoML TP5/TP6

Le TP5 du cours compare FLAML et les interfaces low-code Orange/KNIME; le TP6 utilise H2O AutoML. Les supports emploient un jeu de fraude synthétique : celui-ci est exclu de Beyond Numbers. `scripts/build_tp5_tp6_inflation_dataset.py` construit à partir du snapshot certifié une table réelle de variation annuelle de l'IPC national mensuel avec lags 1, 3, 6 et 12. Les 92 lignes vont de 2019-01 à 2026-08 et sont suivies par DVC dans `data/ml/automl.dvc`. Aucun modèle n'a été ajusté. Le préparateur fourni accepte uniquement un CSV dérivé de Gold placé sous `data/ml/` et accompagné d'un manifeste contenant `source_provider=data.gov.ma`, `gold_sha256`, `dataset_sha256`, `period_column`, `target_column`, `feature_columns` et `frequency`. Les colonnes de feature doivent être numériques, le calendrier complet et le fichier ordonné. Les variables contenant `future`, `target_t+`, `label` ou `outcome_after` sont refusées.

Une fois le dataset laggé validé et suivi par DVC, préparer les mêmes partitions pour chaque outil :

```powershell
python scripts/prepare_ml_automl_splits.py `
  --dataset data/ml/automl/inflation_national_yoy.csv `
  --manifest data/ml/automl/inflation_national_yoy.manifest.json `
  --output work/mlops/automl-demo/<dataset-id>
```

Le programme écrit `train.csv`, `validation.csv`, `test.csv` et `split_manifest.json` dans cet ordre temporel. Pour l'instantané courant, les partitions sont 56 lignes (2019-01–2023-08), 18 (2023-09–2025-02) et 18 (2025-03–2026-08). Il ne lance aucun entraînement. FLAML, H2O, Orange et KNIME ne sont pas présents dans l'environnement actif; aucune comparaison ni performance n'est revendiquée. Les candidats AutoML doivent être réglés sur train/validation et évalués une seule fois sur test, en face de la baseline naïve du même jeu.

Le runner FLAML du TP5 est borné à 60 s et un job, avec `rf` et `extra_tree`; la validation fournie respecte l'ordre du calendrier, et le test n'est lu qu'après sélection. Les métriques AutoML portent sur un backtest roulant à horizon 1 mois : les retards d'un mois sont observés au fur et à mesure, jamais sur plusieurs mois d'un unique point d'origine. Après installation de l'extension épinglée :

```powershell
python -m pip install -r requirements-ml-flaml-py314.txt
python scripts/run_flaml_inflation_automl.py --time-budget 60
```

Pour Orange ou KNIME, importer les mêmes fichiers `train.csv` et `validation.csv`, sélectionner `target_yoy_percent` comme cible de régression, régler le workflow avec la validation chronologique fournie et scorer une seule fois sur `test.csv`. Désactiver tout split aléatoire intégré. Enregistrer le workflow et son export séparément; comparer MAE/RMSE à `lag_1` avec le même test. FLAML/Orange/KNIME n'ont pas été installés ni exécutés ici.

Le runner TP6 `scripts/run_h2o_inflation_automl.py` fixe `seed=20261208`, `nfolds=0` (pas de folds aléatoires), choisit le leader sur validation, puis ne consulte le test qu'une fois. Il limite H2O à un thread, 3 Go et cinq modèles maximum. Après installation de l'extension épinglée et vérification Java, l'exécution est :

```powershell
python -m pip install -r requirements-ml-h2o-py314.txt
python scripts/run_h2o_inflation_automl.py --max-runtime-secs 90
```

Le rapport et le modèle réel vont dans `work/mlops/automl-demo/h2o-tp6/`; MLflow reçoit le rapport, le modèle et les paramètres. Le run est éducatif et ne promeut jamais son modèle. Pour versionner l'export DVC après inspection, copier le run sous `data/ml/automl_artifacts/h2o-tp6`, puis `dvc add data/ml/automl_artifacts` et committer le `.dvc` produit. Cette commande d'entraînement n'a pas été exécutée ici : H2O n'est pas installé.

## Docker et Kubernetes

Construire l'image du service depuis la racine du dépôt :

```powershell
docker build -f Dockerfile.ml -t beyond-numbers-ml-api:local .
```

Le manifeste Kubernetes est un `Deployment` mono-réplique et un `Service` interne `ClusterIP`; il ne crée ni Ingress ni secret. Avant application, préparer dans le cluster un PVC nommé `beyond-numbers-ml-model` contenant le paquet approuvé en lecture seule et un Secret `beyond-numbers-ml-api` avec la clé `MEI_ML_API_KEY`. Le manifeste désactive le compte de service monté, impose un utilisateur non-root, limite les ressources et expose readiness/liveness séparément :

```powershell
kubectl apply --dry-run=client -f infrastructure/kubernetes/ml-inference.yaml
kubectl apply -f infrastructure/kubernetes/ml-inference.yaml
kubectl rollout status deployment/beyond-numbers-ml-api
kubectl port-forward service/beyond-numbers-ml-api 8004:8000
```

Une validation `--dry-run=client` vérifie la syntaxe côté client seulement; elle ne prouve ni la disponibilité d'un cluster, ni la construction de l'image, ni le succès d'un déploiement. Les secrets et le modèle de production ne sont jamais créés par un manifeste générique.

## Validation de cette étape

- `pytest tests/test_ml_campaign_contract.py tests/test_mlops_inference.py -q` : tests unitaires du contrat, de l'API (logique de garde), et du PSI.
- Les tests HTTP end-to-end, la construction Docker et le déploiement Kubernetes restent à exécuter sur un hôte disposant d'un runtime opérationnel. Aucun résultat de déploiement n'est présumé.
- Aucun modèle de production n'est chargé par défaut. Tant qu'un champion justifié hors échantillon n'a pas un manifeste approuvé, la readiness reste fermée et aucune prévision n'est publiée.

## Résultats réels des pilotes TP5 et TP6 (2026-12-09)

Cette section met à jour les passages de préparation ci-dessus qui indiquaient que FLAML et H2O n'étaient pas encore installés ou exécutés. Les deux runners ont été exécutés après gel du contrat commun et installation de leurs dépendances. Aucun résultat n'est promu.

Les deux expériences utilisent le même dataset mensuel certifié, empreinte `57de784357c5638054f60b11a145f72ee384837a8b320f6477398a46791c737f`, dérivé du Gold dont l'empreinte est `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`. Split chronologique : train 56 lignes (2019-01 à 2023-08), validation 18 (2023-09 à 2025-02), test 18 (2025-03 à 2026-08). La baseline est la dernière valeur (`lag_1`).

| Run | Meilleur candidat | MAE test | RMSE test | Run MLflow |
|---|---|---:|---:|---|
| TP5 FLAML (`rf`) | Random Forest | 0.5467 | 0.6678 | `bc84e6381f434329a31c5745c9a37c86` |
| TP6 H2O (`GLM_1_AutoML_1_20261209_22000`) | GLM | 0.8165 | 0.9016 | `07d5630f84994a849d34f598dc84fd1a` |
| Baseline `lag_1` | Dernière valeur | **0.5002** | **0.6399** | comparaison de référence |

Les deux candidats sont moins performants que la baseline sur le test; celle-ci reste donc le champion de référence. H2O a signalé que 56 observations d'entraînement ne suffisent pas aux paramètres par défaut de certains algorithmes (`min_rows=100` exigeant au moins 200 observations); son leader observé est un GLM. Ces pilotes valident l'installation, l'exécution chronologique et le tracking, pas la fiabilité statistique ni une capacité de généralisation robuste. Ils sont éducatifs et ne sont pas des modèles de production.

Artefacts locaux non suivis par Git : `work/mlops/automl-demo/flaml-tp5/` et `work/mlops/automl-demo/h2o-tp6/`. Les runs se trouvent dans la base MLflow locale `work/mlops/mlflow/mlflow.db`. FLAML et H2O sont installés dans l'environnement isolé; Java 17 a été utilisé pour H2O. Le runner H2O convertit son chemin `ice_root` en chemin Windows 8.3 quand le chemin du projet contient des espaces.

## Résultats réels TP7 et TP8 (2026-12-09)

Le flow Prefect `scripts/ml_campaign/validate_automl_pilots_flow.py` a validé les deux rapports réels sans réentraîner les modèles. Il a contrôlé l'identité Gold/dataset, les périodes chronologiques et les métriques, puis écrit `work/mlops/automl-demo/tp7-prefect-comparison/report.json`. Le run MLflow du gate est `ca7b37f15afb4a45b105b5dce607f722`; il est terminé et conserve `naive_lag_1` comme champion de référence, sans promotion. Sur cette machine, le lancement local a nécessité de retirer les variables proxy SOCKS du seul processus Prefect pour que son serveur local puisse joindre `127.0.0.1`.

Le TP8 a généré une importance par permutation sur le test chronologique de 18 mois du modèle FLAML gelé, sans réentraînement ni réglage. Augmentation moyenne de MAE après permutation : `lag_1` +0.1446, `lag_3` 0.0000, `lag_6` 0.0000 et `lag_12` -0.0093, avec 20 répétitions et seed `20261208`. La faible taille du test et les lags corrélés rendent ce classement instable; ces valeurs décrivent la sensibilité prédictive et ne sont pas des effets causaux. Rapport : `work/mlops/automl-demo/tp8-explainability/flaml_permutation_importance.json`; run MLflow : `456ab579e85b489cb35e9438c23dcfe0`.

Pour le TP10, `tests/test_mlops_http_api.py` vérifie la route HTTP d'inférence avec un modèle factice de test : readiness, refus sans clé (401), rejet du mauvais horizon (422) et réponse conforme (200). Ce test ne charge ni ne promeut un vrai modèle. Pour le TP11, Streamlit affiche le statut et n'ouvre le formulaire de prévision qu'après readiness; le client utilise la clé côté serveur et envoie l'historique à l'API authentifiée. Le test UI vérifie le parcours avec un modèle factice. Aucune prévision réelle n'est montrée tant que le champion n'a pas été approuvé. La variable `MEI_ML_API_KEY` reste vide dans `.env.example` et doit être configurée dans le `.env` local, sans être commitée.

Le volet low-code TP5 est préparé avec Orange3 `3.41.0` et PyQt5 `5.15.11` dans `work/mlops/venvs/orange-py312/`, séparé du venv de campagne Python 3.14. Le lock reproductible est `requirements-ml-orange-py312.lock`. `scripts/ml_campaign/build_orange_tp5_workflow.py` produit deux tables Orange `.tab` dont le statut des colonnes a été validé par Orange : `period` en méta, quatre lags numériques en variables et `target_yoy_percent` en cible. Il génère le workflow `work/mlops/automl-demo/orange-tp5/inflation-validation.ows` (File train + File validation + Linear Regression + Test and Score); le jeu test reste hors du workflow. Le workflow est généré et relu par le registre Orange, mais le candidat Orange n'a pas encore été ajusté ni scoré dans l'interface graphique. Pour l'ouvrir :

```powershell
.\work\mlops\venvs\orange-py312\Scripts\orange-canvas.exe `
  .\work\mlops\automl-demo\orange-tp5\inflation-validation.ows
```

Pour le TP9, `docker`, `kubectl` et `kind` sont présents, mais le moteur Docker renvoie `permission denied` sur `dockerDesktopLinuxEngine` et aucun contexte Kubernetes n'est configuré. La construction de l'image et le cluster local restent à valider lorsque Docker Desktop autorisera l'accès à cette session.

## Actualisation des validations (2026-12-09)

Le pilote Orange3 TP5 a été ajusté via l'API Orange sur les 56 lignes train (2019-01 à 2023-08), puis évalué uniquement sur les 18 lignes validation (2023-09 à 2025-02). Le test final (18 lignes, 2025-03 à 2026-08) n'a pas été lu. Orange Linear Regression obtient MAE `0.7682888` et RMSE `0.9693882`; la baseline `lag_1` obtient MAE `0.6529246` et RMSE `0.8243351`. Décision : `keep_naive_lag_1`; aucune promotion. Run MLflow `549cded377ba40b89b3dda8c77655ba5`, dataset SHA-256 `57de784357c5638054f60b11a145f72ee384837a8b320f6477398a46791c737f`, Gold SHA-256 `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`, modèle local SHA-256 `c068c896f38e437e41433c620390ba73e89457b324353fb81e2dc31befdbfbe9`. Cela valide le modèle Orange et son tracking MLflow, mais pas encore l'exécution du workflow `.ows` dans l'interface graphique.

Le dataset dérivé `data/ml/automl/` a été poussé vers le remote DVC `transfer` (`3 files pushed`). Le contrôle ciblé du snapshot `data/mlops/gold_snapshot.dvc` confirme que son cache et le remote `transfer` sont synchronisés. Le statut DVC global du worktree comporte toujours des différences sur d'autres étapes et artefacts non liés au Gold.

Le contrôle Docker/Kubernetes échoue encore : le processus ne peut pas accéder au pipe `dockerDesktopLinuxEngine` (`permission denied`), et `kubectl` n'a pas de contexte actif. Aucun build d'image ni déploiement n'est revendiqué.
