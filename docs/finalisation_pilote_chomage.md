# Validation du pilote chômage

## Résultat

Orange a rouvert le workflow. Le chargement avec Orange confirme 6 746 lignes Gold et une série nationale, trimestrielle et continue de 80 points. Le générateur contrôle l'indicateur, l'unité et le calendrier 2006T1–2025T4. Le nuage de points suit la date trimestrielle et la valeur en pourcentage. Le rapport éditeur a émis un avertissement NumPy sur les colonnes vides du Gold complet.

Deux applications Python exposent `POST /api/ml/chomage/predict`. Les vérifications TestClient couvrent la réponse, le changement d'année, le rejet du mauvais calendrier et d'un taux hors limites, ainsi que le schéma OpenAPI. Douze tests de régression MLOps sont passés. La prévision reprend le dernier taux fourni à l'horizon d'un trimestre et indique son caractère expérimental. La version du jeu et le run MLflow identifient le benchmark de référence.

Le snapshot local contient 833 471 observations dont 6 746 pour le chômage. Le stage DVC `unemployment_vertical_benchmark` est à jour. Le pointeur `data/mlops/gold_snapshot.dvc` est synchronisé avec le remote `transfer`. La base MLflow contient trois runs temporels, six runs H2O et un run FLAML terminés. Le modèle FLAML restauré reproduit une MAE de validation de 1,408863. Les six modèles H2O ont été rechargés par upload local sur H2O 3.46.0.12. Les fichiers d'importance par permutation sont présents. Le flow Prefect recherche désormais un run terminé correspondant au dataset, aux paramètres et aux scores avant d'en créer un. Deux appels directs à la tâche ont réutilisé les trois identifiants existants. Le rejeu orchestré a expiré à la connexion HTTP au serveur temporaire Prefect avant d'exécuter les tâches.

## Architecture

| Usage | Composants | Rôle |
|---|---|---|
| Application métier | PostgreSQL, FastAPI, Streamlit, Compose | Stocker Gold, servir les indicateurs, visualiser et simuler |
| Reproductibilité | Git et DVC | Versionner le code, l'instantané, les dépendances et les sorties de calcul |
| Expérimentation | Prefect, MLflow, Python | Orchestrer le pilote et tracer les évaluations |
| Exploration et TP | Orange, H2O, FLAML, XAI | Explorer le Gold, comparer les approches et expliquer la sensibilité aux lags |
| Déploiement pédagogique | Dockerfile.ml, Kubernetes | Exécuter le service autonome dans un namespace dédié |
| Historique | Worktrees de domaine et rapports | Conserver les données, expériences, implémentations et preuves des TP |

L'image ML reprend le Dockerfile autonome du worktree MLOps. Son manifeste expérimental déclare deux répliques, un service ClusterIP, des probes et des limites. Le service de production historique conserve son contrat de paquet approuvé. Pour la démonstration, l'application métier garde les routes existantes.

## Statut TP1–TP11

La cartographie des objectifs et des supports est reprise de [jalon_13_tp1_tp11.md](jalon_13_tp1_tp11.md). Les preuves de cette session et les preuves historiques sont indiquées ci-dessous.

| TP | Objectif | Preuve et état |
|---|---|---|
| 1 | Boîte à outils MLOps | Git, DVC et runs MLflow observés. Parcours local vérifié. |
| 2 | Pipeline simple | Stage de benchmark DVC à jour. Reproduction complète non rejouée. |
| 3 | Modèles et artefacts MLflow | Runs terminés confirmés. Signature et alias candidat documentés historiquement. |
| 4 | Versionnement des données | Pointeur Gold synchronisé avec le remote. |
| 5 | AutoML et low-code | Orange rouvert avec données vérifiées. MAE FLAML reproduite après restauration. |
| 6 | AutoML H2O | Six runs terminés et six modèles restaurés avec Java 17. |
| 7 | Orchestration et qualité | Flow et base Prefect présents. Rejeu après correction à vérifier. |
| 8 | XAI | CSV et graphique de permutation présents. Importance descriptive. |
| 9 | Docker et Kubernetes | Manifeste préparé. Moteur Docker inaccessible et API Kubernetes sans réponse dans la session de commande. |
| 10 | API REST | Contrat, cas d'erreur et OpenAPI vérifiés localement. Validation HTTP sur le déploiement à faire. |
| 11 | Clients web et mobile | Parcours Streamlit historique documenté. Navigation avec Gold live et démos Flask/Django non confirmées dans le worktree consolidé. |

## Limites

Les ports 8003 et 8503 étaient occupés et la session de commande n'a pas pu vérifier leur réponse HTTP. MLflow a annoncé son démarrage sur 5003 et Prefect sur 4200. Le navigateur a expiré sur MLflow. Le serveur H2O a démarré avec Java 17 et un répertoire de travail sans espaces, et son contrôle de santé a répondu. Le chargement des six modèles H2O a réussi. La démo visuelle des tableaux de bord reste à confirmer. Compose a accepté la configuration avec le fichier d'environnement existant de work-mlops, sans confirmer son lien avec les conteneurs actifs. Les labels des conteneurs et la persistance PostgreSQL restent à contrôler dès que le moteur Docker répond. Le contexte docker-desktop existe mais son endpoint n'a pas répondu. Aucune réinitialisation ni suppression n'a été effectuée. Le contrôle de provenance Financement réussit après correction de la résolution des fichiers bruts issus de l'ancien worktree.
