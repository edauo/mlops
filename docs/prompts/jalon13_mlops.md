# Beyond Numbers — Laboratoire MLOps TP1–TP11

## Périmètre consolidé

Le worktree candidat est `work-unified`, branche `integration/beyond-numbers-unified`. L'application métier reste le service principal. Les expériences, modèles candidats, outils pédagogiques et preuves TP1–TP11 résident dans le laboratoire MLOps et ne sont pas requis au démarrage de l'application.

Activer le profil isolé depuis la racine du worktree avec `.\scripts\activate_mlops_environment.ps1`. Ce profil isole DVC, Prefect et MLflow sous `work/mlops/` et désactive les traces réseau facultatives. L'ancien chemin de travail `work-mlops` et son script d'activation sont conservés comme provenance historique; ils ne sont pas le répertoire de travail de cette consolidation.

## Parcours de démonstration

Cartographier TP1→TP11 à partir des documents de cours disponibles et ne pas inventer d'intitulés absents. Couvrir la préparation et les schémas, le suivi MLflow et le registre, DVC, les pipelines, AutoML et l'outil low-code sur données de démonstration séparées, l'orchestration Prefect, l'explicabilité, l'API d'inférence, Docker, Kubernetes et la consommation/monitoring. Toute prévision demeure expérimentale tant qu'un modèle n'a pas été explicitement approuvé.

Préserver l'isolation des bases SQLite, artefacts, caches DVC, worktrees, budgets mémoire et journaux sans secrets. Les bases historiques restent séparées; le catalogue commun pointe vers les sauvegardes sans fusion physique. Les URI historiques sont des références de provenance et ne sont pas garanties accessibles après archivage des anciens worktrees.

Aucun entraînement de modèle métier, changement du Gold canonique, promotion de modèle ou dépendance entre l'application métier et le démarrage du laboratoire dans ce jalon.

## Vérification et retour arrière

Exécuter seulement les tests non entraînants appropriés au changement. Si Docker, Kubernetes, Orange ou un outil AutoML ne peut pas être lancé sur la machine, enregistrer la commande et la preuve du blocage sans déclarer le test réussi. Les artefacts de travail sont placés dans `work/mlops/`. Chaque lot est commité séparément; pour revenir sur un lot, créer un revert du commit correspondant plutôt que réécrire l'historique.
