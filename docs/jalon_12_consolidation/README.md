# Jalon 12 — Rapport d’intégration

Date : 6 décembre 2026
Branche : `integration/j12-consolidation`
Baseline : `62f902353872dca5a92abfe45a4db5dcbf6f0e3f`

## État

Les cinq branches ont été réunies dans un worktree indépendant. Les artefacts des quatre chantiers data et une copie indépendante des Raw et du Gold de référence sont présents. Le build Gold hors ligne reproduit exactement le fichier de faits de référence : 365 654 faits, même SHA-256 `396b2ea8a401e774811e8ac0c2bd82adc732edf083cca3b402f3977afae68f0a`.

La consolidation des nouveaux candidats dans le Gold certifié reste en attente. Le Gold central n’a donc pas été élargi : les fichiers candidats sont conservés en staging et les observations `REVIEW` restent exclues. Les parseurs Construction, Sector et Environment n’ont pas pu être rejoués, car `xlrd==2.0.2` est absent et PyPI ne résout pas depuis cet environnement.

## Jalons

| Jalon | État constaté |
|---|---|
| 12.1 Audit des branches | Terminé |
| 12.2 Worktree et copies isolées | Terminé |
| 12.3 Fusion des cinq branches | Terminé dans ce worktree |
| 12.4 Récupération des artefacts | Terminée, hashes identiques |
| 12.5 Gold Builder V2 | Partiel : contrats audités, candidats conservés hors du Gold certifié |
| 12.6 Validation Gold | Référence validée; extension non publiée |
| 12.7 Assistant V2 | Fusionné; tests fonctionnels incomplets |
| 12.8 Environnement et tests | Partiel, dépendance `xlrd` manquante |
| 12.9 PostgreSQL et API | Bloqué : Docker et PostgreSQL indisponibles |
| 12.10 Benchmark LLM | Bloqué : Ollama/Qwen indisponible; Gemini non configuré |
| 12.11 DVC et Git | Git versionné; DVC indisponible |
| 12.12 Rapports | Présents dans ce dossier |

Consulter les rapports individuels pour les preuves, les limites et les commandes de reprise. La branche d'intégration n'est pas fusionnée dans `master`.

## Réorientation du Jalon 12C — 8 décembre 2026

La priorité du projet devient la validation de la donnée Gold, le versionnement DVC et l'implémentation des concepts MLOps. L'Assistant V2 déjà développé est préservé ; son benchmark Qwen/Gemini, le RAG, le fine-tuning, le multi-agent et l'interface conversationnelle sont reportés.

| Travail | Priorité / état |
|---|---|
| Validation du Gold (833 471 faits) et non-régression | Prioritaire |
| Chargement PostgreSQL isolé et validation FastAPI Gold | Prioritaire; le worktree Work ne peut pas accéder au moteur Docker local |
| Versionnement DVC et reproductibilité | Prioritaire; utiliser le cache DVC local au worktree |
| Audit de faisabilité ML et audit des composants MLOps | Jalon 13; aucun entraînement avant validation de la stratégie |
| Assistant V2, Gemini/Qwen, RAG, fine-tuning, multi-agent, chat UI | Reporté; aucun travail d'optimisation pendant cette phase |

Le contrôle PostgreSQL local est dans `scripts/jalon_12c_local_postgres_validation.ps1`. Il crée un cluster PostgreSQL 17 temporaire dans `work/`, charge le snapshot DVC et appelle les endpoints Gold, puis arrête et supprime uniquement son cluster. La migration additive `005_gold_optional_source_sheet.sql` autorise les 22 ressources sans feuille. Le dernier chargement local a passé les neuf commandes `COPY`, dont 833 471 faits; le contrôle API a échoué à l'assertion `/api/gold/indicators`. Les assertions affichent maintenant le statut et le corps HTTP pour diagnostiquer cette route. Relancer depuis PowerShell local avec `.\scripts\jalon_12c_local_postgres_validation.ps1`. L'ancien script Docker `scripts/jalon_12c_isolated_validation.ps1` reste également disponible.

La branche reste `integration/j12-consolidation`. Ne pas fusionner ni appliquer ces changements à `master` sans autorisation.
