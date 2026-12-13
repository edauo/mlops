# Reprise de la validation Beyond Numbers

## Matrice TP1–TP11

| TP | Statut | Preuve et limite |
|---|---|---|
| 1 · Chaîne MLOps | Vérifié | Branche d’intégration et outils actifs. Le ledger DVC a été réexécuté et les trois runs du pilote retrouvés dans la base MLflow. |
| 2 · Pipeline | Vérifié sur le pilote | `dvc repro tp1_tp4_gold_ledger` a relu 833 471 faits. Le workflow chômage a exécuté `dvc repro unemployment_vertical_benchmark` sur les sorties à jour. La reconstruction du Gold depuis les sources est une vérification distincte. |
| 3 · Registre et artefacts MLflow | Vérifié dans la base historique | Le run modèle 549cded377ba40b89b3dda8c77655ba5 est FINISHED. L’alias candidate pointe vers la version 1 de BeyondNumbersInflationNaiveBaseline. Les runs chômage sont dans la base unifiée. |
| 4 · Versionnement DVC | Vérifié sur le snapshot | Cache et remote `transfer` synchronisés pour `gold_snapshot.dvc`. Ledger régénéré depuis le snapshot certifié. Les expériences tp4-gold-version-ledger sont présentes dans Git. |
| 5 · AutoML et low-code | Validation antérieure conservée | Orange a rouvert le workflow chômage. Aucun entraînement du TP5 n’a été relancé. |
| 6 · H2O AutoML | Validation antérieure conservée | Le serveur H2O répond dans la session de lancement et les six modèles sauvegardés ont été rechargés pour la démonstration. |
| 7 · Orchestration Prefect | Vérifié | Serveur persistant sur 4200, `/api/health` HTTP 200. Run `43989650-c7bf-4382-8c43-7a7d3922b2ee` COMPLETED, tâches `reproduce` et `record` COMPLETED. Les trois identifiants MLflow sont identiques avant et après. |
| 8 · XAI | Validation antérieure conservée | Artefacts et résultats de permutation documentés dans [le rapport pilote](finalisation_pilote_chomage.md). |
| 9 · Docker et Kubernetes | Bloqué sur le déploiement | Compose accepte le fichier d’environnement de work-mlops. Le moteur refuse l’accès depuis Codex et l’API Kubernetes ne répond pas. Les Pods et leur autoréparation restent à tester. |
| 10 · API REST | Partiel | POST HTTP réel sur Uvicorn 8004, HTTP 200 pour un taux observé de 13,1 le 1er octobre 2025, prévision expérimentale de 13,1 le 1er janvier 2026. Le protocole de fraude sécurisé du support et son déploiement conteneurisé restent à valider. |
| 11 · Web et mobile | Partiel | Flask a répondu 200 et 422 sur un contrôle de disponibilité local. Le projet Flask de fraude, le projet Django et le client mobile du support ne sont pas présents dans le worktree. Django n’est pas installé dans l’environnement observé. |

Les supports originaux TP9–TP11 utilisent le modèle de fraude `models/model.pkl` et une référence attendue de 0,8899. La requête d’inférence ci-dessus porte sur le chômage. Les preuves du pilote et celles de l’exercice de fraude sont distinctes.

## Gold, Docker et interface

- L’accueil affiche la couverture Gold lorsque le catalogue historique est vide. Le parcours Streamlit corrigé a été vérifié par AppTest à partir du CSV Gold réel, avec réponses HTTP simulées. Les 1 200 lignes de l’indicateur sont lues sur les offsets 0, 500 et 1 000. Le filtre Ensemble | National produit 80 points ordonnés et un graphique. La suite ciblée de 12 tests passe, y compris la simulation, l’API Gold et le contrôle de qualité MLOps.
- Le snapshot DVC certifié a été chargé dans une instance PostgreSQL 17 isolée sur 55440. Après un redémarrage contrôlé, le test a relu 833 471 faits. Il confirme zéro doublon de grain, zéro source orpheline, zéro ligne en revue publiée et sept endpoints Gold fonctionnels. Cette preuve porte sur l’instance isolée.
- Le navigateur a ouvert Streamlit sur 8503 et Swagger sur 8003. La version active propose encore les pages Assistant IA et Machine Learning et son Swagger affiche seulement `/api/ml/status` dans la section ML. Le GET réel `/api/gold/domains` expose 352 808 observations, dont 6 746 pour le chômage. Cela confirme que le serveur actif doit être redéployé et que le Gold complet doit être contrôlé avant tout changement de volume.
- La reconstruction depuis les sources a échoué sur le contrôle de 470 107 candidats spécialistes. Le worktree a présenté 457 568 candidats et ne contenait pas les répertoires `market_integration`, `sector_integration` et `environment` attendus par le constructeur Gold. Le test de provenance Financement passe. Les 12 539 lignes manquantes et leurs manifestes de provenance ont été retrouvés dans les livraisons existantes et copiés dans le worktree. Les empreintes SHA-256 des 52 sources brutes référencées correspondent. Le pointeur DVC historique de data/processed ne contient pas les trois livraisons. Le registre de certification généré par ce test reste hors du commit.
- Le `dvc repro --dry` global atteint les stages historiques RAG et échoue sur `data/rag/corpus.jsonl` absent. Le parcours de démonstration vise les deux stages chômage et le ledger Gold. RAG et les fonctions expérimentales d’interface restent dans le dépôt pour préserver l’historique et leurs consommateurs éventuels.

## Diagnostic Windows

Le client Codex utilise le contexte `desktop-linux` et son groupe `docker-users` est actif. Windows lui attribue le niveau d’intégrité faible. Les refus Windows concernent les pipes `dockerDesktopLinuxEngine`, `docker_engine` du contexte default et `dockerBackendApiServer`. Le contexte `docker-desktop` est enregistré et son endpoint Kubernetes local ne répond pas depuis Codex. La comparaison avec le terminal de l’utilisateur permettra de confirmer si le refus est limité à la session Codex.

## Démonstration et redéploiement

Utiliser [le guide du pilote](demonstration_pilote_chomage.md) pour montrer Orange, la prévision, les runs MLflow et la restauration H2O. Le workflow Orange est ouvert. Les onglets actifs Streamlit et Swagger ont été ouverts et contrôlés. Le navigateur a expiré sur les services MLflow, Prefect et H2O lancés dans la session de commande.

Dans un PowerShell Windows habituel, vérifier les conteneurs en affichant uniquement les noms, images, ports et labels Compose. Ces commandes évitent d’afficher les variables d’environnement des conteneurs.

```powershell
docker context show
docker version --format '{{.Server.Version}}'
docker ps --format '{{.Names}} {{.Image}} {{.Ports}} {{.Label "com.docker.compose.project"}} {{.Label "com.docker.compose.project.working_dir"}}'
docker desktop kubernetes status
kubectl --context docker-desktop --request-timeout=5s get nodes
```

Depuis `work-unified`, vérifier ensuite `docker compose --env-file ../work-mlops/.env config --quiet`. Avant de reconstruire, confirmer que les trois services appartiennent au projet et au réseau Compose visés, relever le montage de PostgreSQL et vérifier le nombre de faits publié par `/api/gold/domains`. Une fois ces préconditions vérifiées, reconstruire et recréer seulement backend et frontend en ciblant le nom de projet confirmé. Contrôler le service PostgreSQL existant, le montage avant et après, les endpoints `/health` et `/api/gold/domains`, la requête Swagger et les filtres et la simulation Streamlit. La base existante et le snapshot complet doivent rester disponibles pendant la validation du chargement.

Pour le TP9, réutiliser le nœud kind existant lorsque `kubectl get nodes` indique Ready. Construire l’image de démonstration depuis `Dockerfile.ml` et s’assurer qu’elle est visible côté nœud. Appliquer `infrastructure/kubernetes/unemployment-experimental.yaml`, vérifier les deux Pods Ready et les endpoints, tester la route d’inférence via port-forward, puis supprimer un seul Pod de cette démonstration et constater l’apparition d’un nouveau Pod Ready. Le support original demande également une mise à jour progressive et un retour arrière.

Pour Prefect, démarrer le serveur avec le même `PREFECT_HOME` que le flow et fixer `PREFECT_API_URL=http://127.0.0.1:4200/api` dans le terminal qui lance le flow. Le run de démonstration est `/runs/flow-run/43989650-c7bf-4382-8c43-7a7d3922b2ee`. Montrer les tâches DVC et MLflow terminées et comparer les identifiants de runs avant et après.
