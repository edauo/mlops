# Pilote vertical chômage — benchmark du 9 décembre et intégration UI du 14 décembre 2026

Ce livrable est une validation partielle. L’extraction PostgreSQL, la vérification visuelle MLflow/Streamlit, le packaging des modèles et la chaîne Prefect complète ne sont pas validés.

## Données réellement contrôlées

Snapshot CSV Gold certifié, SHA-256 des faits `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`. 6 746 lignes, dix indicateurs, 5 840 trimestrielles et 906 annuelles, 169 séries, aucune valeur vide. Les unités sont `%` et `POURCENTAGE`. La géographie est portée par les catégories composées (National/Rural/Urbain), pas par une dimension géographique renseignée. Ne pas interpréter ce champ vide comme une absence de couverture nationale. Voir `eda.json`, `series.csv` et `gold_chomage.csv` sous `reports/ml/unemployment/vertical`.

Série retenue : taux de chômage selon les tranches d’âge et le milieu, catégorie `Ensemble | National`. 80 trimestres consécutifs, 2006Q1–2025Q4. Cible en pourcentage, horizon un trimestre, seuls les retards de la cible sont utilisés; aucun apport macroéconomique supposé disponible. L’absence de dates de publication historiques empêche une affirmation de backtest point-in-time strict. Le calendrier et les doublons sont vérifiés avant entraînement. Les observations annuelles et les autres populations restent séparées.

## Benchmark exécuté

Entraînement initial 2006–2017, validation expansive 2018–2022, diagnostic final expansif 2023–2025 (12 origines). Paramètres sélectionnés uniquement sur la MAE de validation. Le test a été exécuté à nouveau lors de la mise sous DVC, sans modifier le protocole. Il ne constitue donc plus une preuve de test inédit.

| Modèle | MAE validation | MAE test | RMSE test | MASE test |
|---|---:|---:|---:|---:|
| Naïve | 0,615 | 0,450 | 0,524 | 0,613 |
| SARIMA | 0,739 | 0,346 | 0,472 | 0,471 |
| Ridge, 8 retards, alpha 10 | 0,844 | 0,323 | 0,399 | 0,439 |

La baseline gagne en validation. Aucun modèle promu; les meilleurs scores de test des autres candidats ne renversent pas ce choix. Les erreurs sont en points de pourcentage, MASE sans unité (échelle saisonnière calculée sur le pré-test). Les durées enregistrées couvrent les ajustements du diagnostic test, pas tout le tuning. La mémoire et les coefficients Ridge ne sont pas encore instrumentés. Graphiques de prédictions et résidus produits. Aucun lien causal établi.

## Reproductibilité et suivi

`dvc repro unemployment_vertical_benchmark` exécute deux stages ciblés sans lancer les autres domaines. La seconde exécution saute les stages inchangés. Sept fichiers ont été poussés au remote de transfert. Suppression puis restauration par `dvc checkout unemployment_vertical_audit` : SHA-256 identique du CSV `027079ea1fcc6905211ea9a23f0d4f5cb3d40af898ee2a590cc78e96afded171`. Le pointeur Gold certifié reste inchangé.

Trois runs FINISHED ont été créés et relus dans `work/mlops/mlflow.db`, expérience `beyond-numbers/unified/HCP_Chomage/vertical-h1`. Identifiants et URI dans `mlflow_runs.json`. Les runs portent métriques, paramètres, Git, empreintes dataset/DVC et graphiques. Les objets modèles et signatures restent à enregistrer. Aucune expérience historique écrasée.

## Démonstration TP

Depuis work-unified, préfixe Python : `.\.venv\Scripts\python.exe`.

| TP | Application / commande | Preuve et interface | Statut |
|---|---|---|---|
| 1 | Audit / scripts/ml_campaign/audit_unemployment_vertical.py | eda.json, series.csv | PASS CSV; PostgreSQL BLOCKED |
| 2 | Versionnement / -m dvc repro unemployment_vertical_benchmark | dvc.lock; cache et restauration SHA | PASS |
| 3 | Baseline et chronologie / scripts/ml_campaign/benchmark_unemployment_vertical.py | benchmark.json | PASS |
| 4 | Suivi MLflow / fonction record du flow | mlflow_runs.json, artefacts relus; UI non vérifiée | PASS technique |
| 5 | Exploration Orange | CSV UTF-8 disponible; import et workflow non exécutés | BLOCKED |
| 6 | AutoML | H2O/FLAML facultatifs non exécutés sur cette série | BLOCKED |
| 7 | Prefect / scripts/ml_campaign/unemployment_vertical_flow.py | erreur SQLite puis httpx.ConnectTimeout au démarrage du serveur temporaire | FAIL |
| 8 | Explicabilité | résidus produits; coefficients Ridge à compléter | BLOCKED partiel |
| 9 | Service d’inférence et modèles | aucune promotion ni packaging | BLOCKED |
| 10 | Docker/Kubernetes | disponibilité non revérifiée dans cette reprise | BLOCKED |
| 11 | Parcours applicatif | page Chômage et emploi reliée à Gold, au benchmark et à la baseline T+1; PostgreSQL 55432 indisponible, vérification visuelle en attente | CODE PRÊT / VALIDATION BLOQUÉE |

Cette numérotation décrit les démonstrations du pilote; la correspondance exacte avec le support de chaque TP doit être réconciliée avec la matrice existante. Ne pas confondre cette table avec une certification des onze TP.

## Intégration à l’interface — 14 décembre 2026

La navigation Streamlit expose une page **Chômage et emploi** reliée aux routes Gold. Elle affiche la série observée, la provenance, les métriques du benchmark et, pour la seule série trimestrielle « Ensemble | National », la baseline naïve expérimentale de l’API. Le benchmark est inclus dans l’image backend. Aucun modèle n’est promu et la baseline ne constitue pas une prévision métier. La vérification visuelle et la connexion PostgreSQL restent à confirmer.

## Composants et travail restant

Indispensables : contrat Gold, snapshot certifié, modèles existants, validation chronologique, DVC, backend MLflow et API Gold. Le runner historique était attaché aux worktrees sectoriels; le nouveau benchmark réutilise ses fonctions dans work-unified. Cette duplication de boucles doit être réduite avant extension. Prefect reste utile pour orchestrer mais sa disponibilité locale est un blocage réel. Orange et AutoML ne sont pas nécessaires au benchmark minimal.

Restent à terminer : extraction SQL réelle du seul chômage, test de rejet de données invalides, vérification visuelle des interfaces, import Orange compatible, mesure mémoire/temps total, modèle signé, analyse des coefficients et test d’interface. La reproduction sur un second secteur est plausible via un paramétrage du protocole, mais n’est pas encore démontrée et ne doit pas dupliquer l’infrastructure.
