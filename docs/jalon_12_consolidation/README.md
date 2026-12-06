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

Consulter les rapports individuels pour les preuves, les limites et les commandes de reprise. La branche d’intégration n’est pas fusionnée dans `master`.
