# Notes du présentateur — Beyond Numbers

Les notes détaillées sont intégrées dans le PowerPoint.

## Slide 1 — Beyond Numbers

- Présenter le fil rouge : fiabiliser une donnée économique avant d’en tirer une prévision exploitable.
- Le deck distingue les preuves de traitement, les évaluations hors ligne et les composants expérimentaux.
- L’image de couverture est une illustration générée, non une interface du projet.

## Slide 2 — Le résultat principal est un pilote, pas un service prédictif publié

- Annoncer le statut réel pour distinguer un parcours technique démontré d’une mise en production.
- Le benchmark strict choisit la baseline naïve par validation; le test actuel est diagnostique.
- Le pilote porte sur un indicateur HCP précis, pas sur une prévision économique publiée.

## Slide 3 — La fiabilité de la donnée précède le choix du modèle

- Le premier problème est la structure et la traçabilité des tableaux.
- Le périmètre prédictif est Ensemble | National sur 80 trimestres.
- Aucun chiffre macroéconomique externe n’est ajouté.

## Slide 4 — Quatre objectifs structurent le travail

- Les preuves se répartissent sur plusieurs jalons et domaines source.
- Ne pas confondre la préparation HCP/CNSS historique et le vertical chômage final.
- La promotion et le redéploiement ne sont pas clos.

## Slide 5 — La chronologie montre un périmètre construit par étapes

- Les jalons sont ordonnés selon l’historique documentaire; aucune date absente n’est inventée.
- J7 déclarait NO-GO faute de cible exploitable; J13 documente ensuite un vertical HCP.
- Le HEAD actuel eb42a4e suit le commit de référence a615aae.

## Slide 6 — Une architecture relie les preuves data au service expérimental

- Lire le flux comme une chaîne logique, pas comme un système entièrement déployé.
- La branche chômage rejoint le Gold consolidé puis le benchmark hors ligne.
- CNSS apporte des preuves historiques distinctes et n’alimente pas le benchmark chômage.

## Slide 7 — Développé, testé et déployé sont trois statuts différents

- Présence de code signifie développé; un rapport d’exécution signifie testé.
- Les ports vérifiés sont fermés et aucun cluster fonctionnel n’a été confirmé.
- Ne pas présenter l’interface expérimentale comme un service en ligne.

## Slide 8 — Le vertical chômage utilise une source officielle du HCP

- Le classeur source est sous data/raw/HCP_Chomage.
- La période évaluée va de 2006Q1 à 2025Q4.
- Une autre préparation HCP sexe/région restait REVIEW_REQUIRED et n’est pas la série de ce benchmark.

## Slide 9 — L’ingestion conserve l’original et sa provenance

- L’empreinte identifie le fichier utilisé par le vertical actuel.
- Les conclusions d’un ancien jalon sur un autre dataset HCP ne concernent pas ce fichier.
- Aucun téléchargement ni réentraînement n’est exécuté pour cette présentation.

## Slide 10 — L’audit a mesuré le corpus avant toute fusion

- Ces chiffres décrivent l’audit général et non le seul vertical chômage.
- Les unités, géographies, bases et périodes sont conservées séparément.
- Les 317 empreintes brutes correspondent au manifeste; les feuilles en quarantaine ne sont pas effacées.

## Slide 11 — Le nettoyage applique des règles avec des portes de revue

- La préparation par sexe/région restait REVIEW_REQUIRED tant que zéros et provenance n’étaient pas clarifiés.
- Le Gold final de reprise publie zéro ligne REVIEW.
- Les règles sont adaptées à la source et non appliquées indistinctement.

## Slide 12 — Les couches observées sont Raw → Silver → Gold

- J4 décrit aussi RAW → STAGING → VALIDATED → ANALYTICS pour un pipeline CNSS distinct.
- Le niveau Silver HCP ne fusionne pas des tables incompatibles.
- La présentation ne rebaptise pas STAGING en Bronze sans preuve.

## Slide 13 — La reprise Gold a restauré un instantané vérifiable

- Le rapport de reprise récent prévaut sur l’ancien instantané J12 de 365 654 faits.
- L’empreinte Gold est 3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24.
- training_performed=false dans le ledger décrit la certification amont de Gold et non le benchmark J13.

## Slide 14 — PostgreSQL a été validé sur une base isolée

- C’est une preuve locale de persistance, pas un service hébergé en production.
- Le contrôle a relu les faits après redémarrage.
- Rapport et contrôles SQL disponibles, capture d’interface absente.

## Slide 15 — Le vertical chômage contient 6 746 lignes dérivées de Gold

- Le champ géographie est vide pour certains indicateurs; National/Rural/Urbain sont dans category.
- 1 200 lignes portent sur âge/milieu et 1 200 sur sexe dans les extractions rapportées.
- La cible est un sous-ensemble des 6 746 lignes.

## Slide 16 — L’EDA révèle des séries et fréquences multiples

- Les 169 séries ne sont pas concaténées en une cible.
- Le filtre fréquence évite de mélanger les cadences.
- eda.json et benchmark_series.csv documentent le périmètre.

## Slide 17 — La cible couvre 80 trimestres nationaux

- La courbe provient du CSV dérivé utilisé par le benchmark.
- Les dernières valeurs sont 12,8 au T2 2025, 13,1 au T3 et 12,9 au T4.
- La série courte justifie une baseline et une validation temporelle.

## Slide 18 — Le problème est une prévision à un trimestre

- L’horizon est H=1.
- MASE est sans unité; MAE et RMSE sont en points.
- Le modèle ne prétend pas établir une relation causale.

## Slide 19 — Le feature engineering reste volontairement sobre

- Les retards capturent l’inertie; aucune variable macro n’a été intégrée.
- Ridge strict utilise 8 lags; runs H2O/FLAML en utilisent 4.
- Cette simplicité facilite l’audit, mais réduit l’information explicative.

## Slide 20 — La validation chronologique réduit le risque de fuite

- Le découpage temporel évite une permutation aléatoire du futur dans le train.
- Le jeu de test actuel a été réutilisé pour diagnostic.
- Le pilote historique a un protocole et un point de test différents.

## Slide 21 — Git trace l’évolution du projet et des preuves

- HEAD complet : eb42a4ee56a50613a830069ecb9033680b4439fe.
- Les fichiers locaux non suivis sont le rapport J13 et mlflow_runs.json; ils sont cités comme preuves non commitées.
- Aucune donnée ni code source n’a été changé pour produire le deck.

## Slide 22 — DVC versionne l’instantané de données séparément du code

- DVC version 3.67.1.
- Le versionnement lourd est distinct de Git; la restauration documentée a retrouvé le hash de série.
- Aucune synchronisation n’est lancée pour cette présentation.

## Slide 23 — Le pipeline chômage est ciblé en deux étapes DVC

- Le dry-run global échoue sur un corpus RAG historique manquant; le parcours chômage ciblé est documenté séparément.
- Une restauration a vérifié l’empreinte de la série.
- Aucune étape DVC n’est relancée ici.

## Slide 24 — Prefect a orchestré un run de reprise réussi

- L’API Prefect répondait sur le port 4200 lors de cette validation; ports fermés aujourd’hui.
- C’est une exécution documentée, pas la preuve d’une planification continue.
- Aucune capture de l’interface Prefect n’a été conservée.

## Slide 25 — Baseline naïve · dernière valeur

- La baseline répète la dernière valeur observée à t+1.
- Validation MAE 0,615; test diagnostic MAE 0,450, RMSE 0,5244044 et MASE 0,612766.
- Le test 2023–2025 est diagnostique, pas un holdout intact.

## Slide 26 — SARIMA (1,0,0) × (1,0,0,4)

- Ordre saisonnier 4 sur données trimestrielles.
- Validation MAE 0,73911498; test MAE 0,34605262, RMSE 0,4724391 et MASE 0,47122059.
- Le test est diagnostique et n’est pas un holdout final intact.

## Slide 27 — Ridge Regression · 8 retards

- Ridge utilise huit valeurs passées et une pénalisation L2.
- Validation MAE 0,84400516; test MAE 0,32251788, RMSE 0,39940250 et MASE 0,43917328.
- Le rang test ne justifie pas la promotion.

## Slide 28 — Seasonal Naïve · pilote historique

- Le rapport a une seule observation de test en 2023Q1.
- MAE validation 0,850 et test 0,800; RMSE/MASE non fournis.
- Ne pas classer face aux 12 origines du test J13.

## Slide 29 — ETS · pilote historique

- Variante et paramètres non archivés dans la preuve consultée.
- MAE validation 0,6378957 et test 0,7309295 sur une observation.
- Résultat distinct du benchmark J13.

## Slide 30 — H2O GLM · validation AutoML

- MAE 0,9587117; RMSE 1,2567928; R² 0,2484163.
- Split 44/20, quatre lags et nfolds=0; aucun score test.
- Hyperparamètres disponibles dans MLflow.

## Slide 31 — H2O DRF · validation AutoML

- MAE 1,5705713; RMSE 1,8403124; R² -0,6115102.
- Protocole de split différent du benchmark strict.
- R² négative sur cette validation.

## Slide 32 — H2O XRT · validation AutoML

- MAE 1,5585475; RMSE 1,8011154; R² -0,5435938.
- mtries=-1; histogram_type Random; seed 48.
- Aucune métrique test disponible.

## Slide 33 — H2O GBM_2 · validation AutoML

- MAE 1,6775290; RMSE 1,9987955; R² -0,9010202.
- Paramètres inscrits dans MLflow.
- Pas de score test.

## Slide 34 — H2O GBM_3 · validation AutoML

- MAE 1,6703576; RMSE 1,9646562; R² -0,8366360.
- Run H2O distinct; aucun score test conservé.

## Slide 35 — H2O GBM_4 · validation AutoML

- MAE 1,6497364; RMSE 1,9513460; R² -0,8118347.
- Paramètres dans MLflow; aucun test indépendant.

## Slide 36 — FLAML Random Forest · validation

- Validation MAE 1,40886256; RMSE 1,63417108.
- Le run consigne baseline naïve 0,615 dans son contexte 44/20.
- Modèle joblib conservé; aucune métrique test.

## Slide 37 — Les scores restent séparés par protocole

- Les splits AutoML ne sont pas agrégés au classement strict.
- La référence naïve 0,615 est celle du contexte FLAML.
- Le test historique ne compte qu’un point.

## Slide 38 — Aucun modèle n’a franchi la porte de promotion

- Le test ne choisit pas après coup le gagnant.
- La MAE test de Ridge ne suffit pas car sa validation est moins bonne.
- Le registry ne montre pas de modèle chômage promu.

## Slide 39 — MLflow centralise paramètres, métriques et artefacts

- La base SQLite confirme dix runs FINISHED dans les trois expériences chômage.
- Le benchmark trace commit, hash, paramètres, métriques et figures.
- Les modèles sauvegardés restent des artefacts d’expérimentation.

## Slide 40 — Orange contient un workflow exploratoire chômage

- Le fichier chomage_beyond_numbers.ows a été analysé; la fenêtre Orange accessible était générique.
- Flux Gold : 6 746 lignes → sélection de colonnes/lignes → Data Table.
- Flux benchmark : 80 trimestres → Data Table, Distributions, Box Plot et Scatter Plot.

## Slide 41 — H2O AutoML automatise l’exploration, pas la décision

- H2O version 3.46.0.12 apparait dans l’expérience.
- Chaque modèle H2O a une slide individuelle.
- Aucun candidat n’a franchi la promotion.

## Slide 42 — FLAML a sélectionné une forêt sous budget de 60 secondes

- Run cacf294bb9604ee7a04d8bbd86c462e3.
- Split 44/20, sans score test.
- Le graphe d’importance place lags 2 et 4 en tête avec incertitude.

## Slide 43 — XAI met en avant les retards 2 et 4

- Le PNG original est conservé dans figures; le visuel de la slide est restylé en bleu nuit, valeurs inchangées.
- Hausse MAE : lag2 0,0863 ± 0,0471; lag4 0,0562 ± 0,0361; lag1 0,0197 ± 0,0364; lag3 0,0061 ± 0,0069.
- Barres d’incertitude larges et série courte; pas d’interprétation causale.

## Slide 44 — FastAPI expose une route expérimentale de prévision

- Le code expose la route et les métadonnées du benchmark.
- Le service de statut n’indique aucun modèle production.
- L’API n’est pas active actuellement.

## Slide 45 — Swagger a vérifié une requête avec un écart de valeur

- Lire ceci comme un smoke test historique, pas une inférence sur la valeur Gold courante.
- Le CSV versionné porte 12,9 au 2025Q4, tandis que le rapport injecte 13,1.
- La réponse répète l’entrée; la donnée doit être resynchronisée avant démonstration métier. Aucun screenshot Swagger disponible.

## Slide 46 — Streamlit a été validé par AppTest

- AppTest valide navigation et visualisation.
- Les réponses simulées ne sont pas une intégration live.
- Aucune capture historique exploitable; ports fermés.

## Slide 47 — Docker reste au stade de configuration

- Syntaxe YAML ne signifie pas exécution.
- Les rapports décrivent un moteur inaccessible.
- Aucune capture de conteneur actif.

## Slide 48 — Kubernetes a un manifeste, sans cluster vérifié

- Le manifeste est une configuration cible, pas une preuve d’application.
- Cluster non joignable lors des vérifications.
- Aucune capture Kubernetes disponible.

## Slide 49 — Les comptes rendus confirment des tests ciblés

- 45/2 provient de J9; 12 tests vient de la reprise.
- Les cinq tests Gold modèle sont cités sans les ajouter une seconde fois.
- Les chiffres sont issus de campagnes différentes.

## Slide 50 — Les résidus montrent les erreurs du diagnostic temporel

- Le PNG source est conservé dans figures; les résidus sont restylés en bleu nuit, valeurs inchangées.
- Les erreurs couvrent 12 trimestres.
- La réexécution DVC rend ce jeu diagnostique.

## Slide 51 — Quatre limites bornent l’interprétation

- Timestamps de publication absents pour un backtest strict point-in-time.
- H2O/FLAML sont en 44/20 et le benchmark strict à fenêtres expansives.
- Le faible historique limite les conclusions.

## Slide 52 — La suite doit renforcer la preuve avant l’automatisation

- Ces éléments sont prospectifs.
- Ajouter des captures authentiques après démarrage contrôlé.
- Définir les critères avant d’évaluer le test final.

## Slide 53 — Le projet a produit une chaîne de preuves traçable

- Les 12 modèles : 3 benchmark strict, 2 historiques, 6 H2O, 1 FLAML.
- Le décompte concerne les candidats chômage repérés dans le worktree.
- Distinguer data engineering validé et production prédictive inachevée.

## Slide 54 — De la donnée brute à une prédiction au statut explicite

- Conclure sur la traçabilité plutôt qu’une promesse de performance.
- Inviter le jury à discuter de validation point-in-time et des critères de promotion.
- Les artefacts et rapports sont disponibles; les captures d’interface ne le sont pas.
