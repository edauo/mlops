# Démonstration du pilote chômage

1. Ouvrir `reports/ml/unemployment/vertical/chomage_beyond_numbers.ows` dans Orange. Dans la branche Gold, ouvrir Select Columns pour choisir les dimensions, puis Select Rows pour filtrer la fréquence et la catégorie. Ouvrir la table pour vérifier les lignes retenues. Dans la branche nationale, ouvrir la table des 80 trimestres, Distributions, Box Plot et le graphique comparant `period` à `value`.
2. Ouvrir http://localhost:5003. Dans Experiments, choisir `beyond-numbers/unified/HCP_Chomage/vertical-h1` puis le run `naive`. Montrer les paramètres, la MAE et les résidus. Ouvrir les expériences H2O et FLAML. Montrer les protocoles avant de comparer les métriques.
3. Ouvrir http://localhost:4200. Dans Flows, choisir **Beyond Numbers - chômage vertical**. Montrer les étapes de reproduction DVC et de suivi MLflow.
4. Ouvrir http://localhost:8503 après confirmation de la connexion Gold. Dans **Chômage et emploi**, montrer la série HCP, le benchmark et la baseline T+1 pour « Ensemble | National ». Le simulateur financier reste un parcours séparé fondé sur les hypothèses saisies.
5. Ouvrir http://localhost:8003/docs après mise à jour du backend. Déplier `POST /api/ml/chomage/predict`, utiliser **Try it out** et envoyer `{"observed_quarter":"2025-10-01","observed_rate_pct":13.1}`. Attendre un taux de 13,1 au 1er janvier 2026 avec le statut expérimental.
6. Ouvrir Docker Desktop, puis Containers. Vérifier les services et leurs ports. Ouvrir Kubernetes et vérifier le nœud avant toute démonstration de réplication.

Voir aussi [la matrice et les preuves de reprise](reprise_validation_tp1_tp11.md).

## Lancement depuis work-unified

Les commandes suivantes supposent les environnements existants et un moteur Docker opérationnel. Avant de démarrer Compose, identifier le projet et le fichier de configuration des conteneurs existants grâce à leurs labels. Réutiliser leurs secrets via le fichier local autorisé et confirmer le volume Gold. Utiliser `docker compose config --quiet` pour contrôler la configuration sans afficher les valeurs.

```powershell
.\.venv-orange\Scripts\python.exe -m Orange.canvas --no-welcome reports/ml/unemployment/vertical/chomage_beyond_numbers.ows
```

Les données Orange dérivent du stage DVC `unemployment_vertical_audit`. Restaurer ses sorties si le CSV manque. Le workflow corrigé est déjà versionné.

```powershell
$env:MLFLOW_DISABLE_TELEMETRY = '1'
& ..\.venv-ml-campaign\Scripts\mlflow.exe server --host 127.0.0.1 --port 5003 --workers 1 --backend-store-uri sqlite:///work/mlops/mlflow.db
```

```powershell
$env:PREFECT_HOME = (Resolve-Path work/mlops/prefect).Path
& ..\.venv-ml-campaign\Scripts\prefect.exe server start --host 127.0.0.1 --port 4200
```

Pour Kubernetes, construire `beyond-numbers-ml-api:demo-v1` depuis `Dockerfile.ml` et vérifier sa présence côté nœud kind. Appliquer `infrastructure/kubernetes/unemployment-experimental.yaml` au contexte `docker-desktop` vérifié. Contrôler le rollout et exposer temporairement le service par port-forward. Tester la route sur ce port, puis supprimer un seul Pod expérimental et constater son remplacement. Effectuer une mise à jour avec une deuxième version d'image effectivement disponible sur le nœud, observer le rollout et vérifier le retour à la révision précédente.

## Restaurer H2O sous Windows

Le processus utilise le Java 17 déjà installé, un thread et 1 Go de mémoire. H2O rejette le chemin temporaire de cette session ainsi que le chemin du projet contenant des espaces. La commande utilise un répertoire de travail sans espaces et conserve la session ouverte pendant la démonstration.

```powershell
$env:JAVA_HOME = 'C:/Program Files/Java/jdk-17'
$env:PATH = "$env:JAVA_HOME/bin;$env:PATH"
New-Item -ItemType Directory -Force C:/workspace/beyond-numbers-h2o-runtime | Out-Null
.\.venv\Scripts\python.exe -i -c 'from pathlib import Path; import h2o; h2o.init(port=54321, nthreads=1, max_mem_size="1G", ice_root="C:/workspace/beyond-numbers-h2o-runtime", bind_to_localhost=True); print([h2o.upload_model(str(p.resolve())).model_id for p in sorted(Path("work/mlops/h2o_models/chomage").iterdir())])'
```

Dans http://localhost:54321, afficher la liste des modèles et ouvrir le GLM pour montrer ses paramètres et ses métriques.
