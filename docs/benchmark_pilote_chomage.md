# Benchmark chômage

La comparaison homogène existante utilise un train initial 2006–2017, une validation 2018–2022, un test 2023–2025, un horizon d'un trimestre et des fenêtres expansives. Les hyperparamètres sont choisis sur la validation. Les métriques d'erreur sont en points de pourcentage.

| Modèle | MAE validation | MAE test | RMSE test | Temps enregistré (s) |
|---|---:|---:|---:|---:|
| Naïf | 0,615 | 0,450 | 0,524 | 0,00008 |
| SARIMA | 0,739 | 0,346 | 0,472 | 0,33208 |
| Ridge | 0,844 | 0,323 | 0,399 | 0,01252 |

La baseline naïve reste la référence selon la MAE de validation. Les résultats du test sont diagnostiques. Les scores H2O (0,960 à 1,680) et FLAML (1,408863) reposent sur une partition fixe et restent historiques. Aucun réentraînement AutoML ni approbation de production n'a été effectué. Les prédictions et résidus historiques sont disponibles dans les artefacts du run référencé par le rapport de validation.

## Contrôle complémentaire en fenêtres expansives

Le Random Forest du pilote FLAML a été réajusté avant chaque origine avec les paramètres déjà retenus sur la validation historique (5 arbres, 7 feuilles au maximum, quatre retards trimestriels, max_features 1,0, graine 20261213, un seul job). Chaque ajustement reçoit exclusivement les observations disponibles avant l'origine. Aucune recherche de paramètres n'a utilisé le test. Ce contrôle local n'a pas modifié le run ni le modèle FLAML historiques.

| Validation MAE | Validation RMSE | Test MAE | Test RMSE | Temps validation / test (s) |
|---:|---:|---:|---:|---:|
| 1,053 | 1,361 | 0,530 | 0,678 | 0,205 / 0,083 |

Ce candidat reste derrière la baseline naïve en validation. Les six modèles H2O ont été restaurés et leurs scores restent ceux du protocole historique à partition fixe.
