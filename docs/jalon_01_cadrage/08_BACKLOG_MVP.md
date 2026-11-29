# 08 — Backlog et priorisation

Le périmètre ferme proposé comprend les Must. Les Should renforcent ce périmètre selon les preuves et les délais. Les Could restent optionnels et les Won't sont reportés. Les dépendances indiquent l'ordre minimal de réalisation après le cadrage et l'audit.

| ID et priorité | User story | Fonctions et dépendances | Acceptation |
|---|---|---|---|
| US-01 · Must | En tant que référent données, je veux importer une ressource autorisée afin de rejouer la même publication. | FON-F01/F04, audit et DATA-13. | Une ressource autorisée fournit un lot versionné et un manifeste. Réacquisition identique sans duplication. |
| US-02 · Must | En tant que référent données, je veux contrôler et promouvoir les données pour préserver l'intégrité du jeu publié. | FON-F02/F03/F04, US-01. | Un lot sain est visible dans sa totalité. Un lot invalide laisse le lot actif accessible et trace son motif de rejet. |
| US-03 · Must | En tant que porteur de projet, je veux consulter un indicateur comparable pour situer mon projet dans le contexte observé. | FON-A01/A03, CU-05, US-02. | Deux observations comparables sur une même dimension, filtres cohérents, source et millésime visibles. |
| US-04 · Must | En tant que porteur de projet, je veux saisir prix, volumes et charges pour calculer le chiffre d'affaires, le résultat simplifié et le seuil. | FON-C01/C02, CU-01, DATA-09/10. | CU-01 passe et les entrées invalides déclenchent des messages explicites. |
| US-05 · Must | En tant que porteur de projet, je veux connaître le premier déficit de trésorerie et les flux reportés pour évaluer ma réserve. | FON-C04, US-04. | M0 à M12 calculés, délai appliqué au bon mois et flux hors horizon affiché. |
| US-06 · Must | En tant que dirigeant, je veux tester une hausse de charges pour mesurer l'écart avec mon hypothèse initiale. | FON-C03, CU-04, US-04/05. | Une variation isolée produit les deltas attendus et les entrées modifiées sont identifiables. |
| US-07 · Must | En tant qu'exploitant, je veux exécuter et diagnostiquer un lot pour récupérer après un échec. | FON-F06, US-01/02. | Une exécution journalisée et une alerte visible en recette. La relance ne duplique pas le lot. |
| US-08 · Should | En tant qu'analyste, je veux comparer des dates pour expliquer une évolution compatible. | FON-A02, US-03, contrat homogène. | Deux dates comparables au minimum et rupture explicitement signalée. |
| US-09 · Should | En tant qu'exploitant, je veux planifier les exécutions selon la mise à jour du jeu. | FON-F06, US-07, cadence qualifiée. | Une récurrence se déclenche et un incident est signalé. |
| US-10 · Could | En tant que dirigeant ou investisseur, je veux lire plusieurs alternatives sur les mêmes critères. | FON-B01, CU-02/03 en mode descriptif, DATA-05/06 selon les critères, US-03. | Des valeurs de périmètre comparable portent unité, période et statut de couverture. |
| US-11 · Could | En tant qu'étudiant, je veux analyser une tendance et évaluer une prévision expérimentale si la série le permet. | FON-D01/D02, DATA-08, US-02. FON-F05 est Should et requis si expérimentation retenue. | Baseline, coupes, métriques, jeu final et version d'expérience documentés. Publication conditionnée aux critères D02. |
| US-12 · Could | En tant qu'analyste, je veux poser une question sur un indicateur et retrouver ses preuves. | FON-E01/E03, DATA-12, US-03. | La réponse cite sa preuve et satisfait ENF-09. L'activation dépend de la disponibilité du corpus. |
| US-13 · Won't | En tant qu'investisseur, je veux ajuster les poids pour expliquer le score des alternatives. | FON-B02, US-10, DATA-11. | Score reproductible et classements bloqués en cas de couverture insuffisante. |
| US-14 · Won't | En tant que dirigeant, je veux analyser une activité multi-offre avec financement et stocks. | FON-C05, US-04/05, données étendues. | Conventions élargies validées sur un dossier comptable de référence. |
| US-15 · Won't | En tant qu'analyste, je veux lire un intervalle d'incertitude calibré par horizon. | FON-D03, US-11. | Couverture et largeur hors échantillon documentées. |
| US-16 · Won't | En tant qu'entrepreneur, je veux interroger mes résultats de simulation via l'assistant. | FON-E02, CU-06, US-05/06/12 et consentement. | Calcul appelé sur paramètres validés, version et hypothèses identifiables. |

**Ordre de livraison proposé.** La branche données US-01, US-02 et US-07 mène à US-03. La branche financière US-04, US-05 et US-06 peut être réalisée indépendamment des fichiers publics dans les jalons ultérieurs. Les deux branches se rejoignent pour la recette du produit combiné.
