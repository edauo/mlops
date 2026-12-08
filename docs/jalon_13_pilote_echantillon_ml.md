# Jalon 13 — pilote ML sur échantillon certifié

Date d'exécution : 8 décembre 2026. Machine locale, exécution CPU séquentielle, un seul chantier actif à la fois.

## Référence et garde-fous

- Gold J12C certifié : `89e9ba294ccd5c15c5065270afea4639dc33b0de`.
- SHA-256 des faits Gold : `3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24`.
- Version DVC : `3.67.1`. Chaque expérience enregistre aussi le SHA-256 du pointeur DVC et du CSV dérivé.
- Les six datasets pilotes restent dans `data/ml/<domaine>/pilot`; Gold et PostgreSQL n'ont pas été modifiés.
- L'échantillon est sélectionné par règles sémantiques et conserve l'historique complet de chaque série. Aucun tirage de lignes aléatoire, aucune imputation et aucun prédicteur externe.
- Les splits sont chronologiques. Le test final reste après les folds de validation; les réglages sont choisis sur la validation uniquement.
- Aucun candidat n'est promu. Ces résultats servent au pré-screening et ne prouvent pas une généralisation à tout le Gold.

## Jeux pilotes

| Domaine | Séries / entités | Lignes | Fenêtre et traitement | SHA-256 du dataset |
|---|---:|---:|---|---|
| Inflation | 4 séries CPI générales : National, Casablanca, Marrakech, Rabat | 464 | 116 mois d'IPC par série; transformation YoY laissant 104 valeurs; horizons 1/3/6 mois; test final de 12 mois | `dd98bd96882fd4670df5339dae0c0c69b32f45d17ea9e20397b5cfb77957c9bb` |
| Chômage | 6 séries trimestrielles comparables | 480 | 80 trimestres par série; horizons 1/4; test final de 12 trimestres | `74c9242e1a810423ac32194d3ee1dac2d41b14499fa4c8b0330036a17a7dc802` |
| Financement | 2 encours trimestriels : immobilier et consommation | 136 | 68 trimestres par série; horizons 1/4; test final de 8 trimestres. La série bancaire mensuelle a été exclue : 257/262 mois observés, avec cinq mois absents entre décembre 2011 et juin 2012. | `27ca13d3e047f2a9fb78635657aacaad10a4af43b17d6d7b6e9e116515f27740` |
| PIB | 1 série nationale : volume chaîné CVS, base 2014 | 50 | 50 trimestres; ETS/SARIMA et baselines; test final de 8 trimestres | `2bd4bcad76d139c64eb22541594787605a6c8f234398a3e6b57ea321135ca345` |
| Régions | 12 régions, 3 indicateurs CNSS en 2022 | 36 | Le clustering est bloqué avant ajustement : les trois unités Gold sont codées « entreprises », y compris la masse salariale; seulement trois variables brutes sont disponibles. | `8a1c93031ed994e65955430f54bd36e4910cc37dc286f91237ec444b1160222a` |
| Anomalies | 3 séries réutilisées : CPI national, chômage total, encours immobilier | 264 | MAD roulant, z-score roulant standard, résidus STL robustes et Isolation Forest; 61 points candidats à examiner, sans labels ni métriques supervisées | `da9978af14a51835070c2b65a2814e278d6408cd548f3f9c145bd3f20bd26135` |

Les tailles ci-dessus sont celles des six fichiers; le jeu anomalies réutilise des faits déjà présents dans inflation, chômage et financement. Il y a donc 1 430 lignes cumulées dans les CSV, moins de faits Gold uniques que ce total.

## Résultats de prévision

Les chiffres ci-dessous sont la moyenne arithmétique des MAE de test par série et horizon à l'intérieur de chaque domaine. Ils ne sont pas comparables entre domaines : leurs unités diffèrent. La validation a choisi les hyperparamètres; le test final n'a pas servi à choisir les candidats.

| Domaine | Baselines et candidats | MAE de test moyen par algorithme | Lecture du pilote |
|---|---|---|---|
| Inflation, points de pourcentage YoY | naïve, saisonnière, ETS, SARIMA, Ridge | naïve **0,3325**; ETS 0,3334; SARIMA 0,5334; Ridge 0,7403; saisonnière 0,8999 | La naïve reste devant de peu. Deux ajustements SARIMA n'ont pas convergé et ont été exclus. La baseline reste candidate de référence. |
| Chômage, points de pourcentage | naïve, saisonnière, ETS, SARIMA, Ridge | SARIMA 0,3814; naïve 0,4604; ETS 0,7339; Ridge 0,9443; saisonnière 0,9646 | SARIMA a la MAE moyenne de test la plus basse, mais la naïve gagne 6 des 12 cas sur validation. Un seul test et six séries ne justifient pas une promotion. |
| Financement, MDH | naïve, saisonnière, ETS, SARIMA, Ridge | ETS **556,2446**; Ridge 733,1233; SARIMA 1 313,0056; naïve 2 065,6612; saisonnière 4 357,7887 | ETS est le meilleur candidat moyen sur ce petit échantillon; validation répartie entre ETS et SARIMA. À confirmer sur d'autres origines avant toute promotion. |
| PIB, millions de DH | naïve, saisonnière, ETS, SARIMA | SARIMA **8 361,7738**; ETS 9 098,9326; naïve 12 047,0000; saisonnière 16 934,1250 | SARIMA gagne les deux cas de validation et la MAE moyenne de test, mais il n'y a qu'une série et deux horizons. Résultat exploratoire seulement. |

Réglages limités au pilote : ETS niveau/tendance; deux ordres SARIMA saisonniers; Ridge autorégressif avec trois valeurs de `alpha`. Les méthodes restent volontairement simples. Les résultats n'incluent ni intervalle de confiance ni validation sur une deuxième période Gold.

## Anomalies et régions

- Les 61 alertes sont des **candidats à revue humaine**, pas 61 anomalies confirmées. Aucune précision, rappel, F1 ou vérité terrain n'a été inventée. STL est rétrospectif; l'Isolation Forest est ajustée sur les 80 % initiaux et score les 20 % restants.
- Le clustering régional n'a pas été ajusté. Il faut d'abord clarifier les unités CNSS et obtenir au moins une quatrième variable comparable. Le Gold canonique reste inchangé.

## MLflow, DVC et traçabilité

Les expériences finales sont isolées : chaque branche possède sa propre base `work/<domaine>/mlflow/pilot_final.sqlite3` et son répertoire `work/<domaine>/artifacts/mlflow/final`. Les artefacts d'évaluation sont `evaluation.json`; les alertes et rapports sont aussi versionnés dans Git sur leur branche. Les bases finales contiennent 151 runs au total : PIB 8, financement 20, chômage 60, inflation 59, régions 1 (gate bloqué), anomalies 3.

Chaque run de prévision enregistre notamment le commit de la branche, le commit du runner, DVC `3.67.1`, le hash du pointeur DVC, le SHA-256 du dataset, les périodes d'entraînement/test, l'horizon, les hyperparamètres, le seed et `COMPUTERNAME` (`MSI`). Les bases d'essai précédentes ne font pas partie des expériences finales.

## Rapports détaillés et branches

- Inflation : `work-ml-inflation/reports/ml/inflation/pilot/forecast_report.json`
- Chômage : `work-ml-unemployment/reports/ml/unemployment/pilot/forecast_report.json`
- Financement : `work-ml-credit/reports/ml/credit/pilot/forecast_report.json`
- PIB : `work-ml-gdp/reports/ml/gdp/pilot/forecast_report.json`
- Régions : `work-ml-regions/reports/ml/regions/pilot/regional_report.json`
- Anomalies : `work-ml-anomalies/reports/ml/anomalies/pilot/anomaly_report.json`
- Construction déterministe des datasets : `scripts/ml_campaign/build_pilot_samples.py`
- Runner de prévision : `scripts/ml_campaign/run_forecast_pilot.py`
- Runner régional/anomalies : `scripts/ml_campaign/run_exploratory_pilot.py`

Les six rapports de mission ont été commités sur leur branche dédiée. Le runner et le présent rapport sont sur `feature/mlops-infrastructure`. Aucun changement n'a été porté à `master` ni au Gold.
