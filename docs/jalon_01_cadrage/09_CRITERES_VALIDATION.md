# 09 — Critères de validation

## Porte J1 → J2 — Autorisation d'auditer

| ID | Vérification | État proposé au 19 novembre 2026 |
|---|---|---|
| J1-01 | Onze fichiers, parcours, spécifications, risques, backlog et décisions reliés. | Dossier remis pour revue. |
| J1-02 | Cible pilote, parcours obligatoires et périmètre financier approuvés. | En attente d'arbitrage Q-01 et Q-04. |
| J1-03 | Règle source, traitement de l'hébergement et priorité de contrôle acceptés. | Exclusivité data.gov.ma acquise. Q-02 et Q-03 ouverts. |
| J1-04 | Attentes académiques ML, MLOps et IA précisées, et livrables conditionnels situés. | Q-05 et Q-06 ouverts. |
| J1-05 | Accord explicite du porteur ou de l'encadrant mandaté pour commencer le Jalon 2. | En attente. |

Le dossier fournit des critères d'éligibilité et un ordre d'examen pour démarrer l'audit après accord. L'acceptation des ressources, la mesure des couvertures et le choix d'une stack appartiennent aux suites du projet. Le MVP combiné dépend de l'acceptation d'au moins une ressource admissible répondant à CU-05. Si aucune ressource ne remplit cette condition, soumettre une révision du périmètre avant réalisation.

## Recette du MVP

Les bancs financiers sont fictifs et indépendants de l'observatoire. Les tests de données utilisent la ressource qualifiée et des fixtures identifiées pour les erreurs techniques.

| ID | Parcours ou capacité | Test | Résultat exigé |
|---|---|---|---|
| V01 | CU-05, US-03 | Consulter au moins deux observations comparables, filtrer, lire l'unité, la période et la source. Examiner un zéro observé, une valeur absente et une dimension non couverte sur des fixtures au besoin. | Tableau et graphique concordants. Trois états distincts et provenance complète. |
| V02 | CU-01, US-04 | Prix 100, coût 60, charges 4 000, ventes 120. Tester aussi charges de 4 001, marge nulle, quantité négative et champ vide. | CA 12 000 MAD, résultat 800 MAD, seuil 100 ventes. Charges de 4 001 donnent 101 ventes. Marge nulle signalée et entrées invalides bloquées. |
| V03 | CU-01, US-05 | Trésorerie 500, investissement 1 000, prix 100, coût 60, charges fixes zéro, 10 ventes à M1 et 10 à M12, aucun autre volume, délai client 1 mois, fournisseur immédiat. Montants en MAD. | M0 −500, M1 −1 100, M2 à M11 −100, M12 −700. Premier déficit M0, minimum −1 100, encaissement de 1 000 en M13 affiché séparément. |
| V04 | CU-04, US-06 | Partir de V02, hausse de 400 MAD des charges et vérifier le seul paramètre modifié. | Seuil +10 ventes et résultat −400 MAD par mois à volumes et autres paramètres constants. |
| V05 | US-01/02/07 | Rejouer la même ressource, injecter clé dupliquée, rupture de schéma, incident de récupération et exécutions concurrentes. | Version saine conforme et reproductible, publication partielle absente, échecs traçables, alerte visible et restauration testée. |
| V06 | Usage du MVP | Faire exécuter CU-01, CU-04 et CU-05 par les profils pilotes. Leur demander d'identifier le millésime public et l'hypothèse modifiée. | Cible ENF-10 atteinte et provenance de chaque résultat comprise. |
| V07 | Contrôles transverses | Vérifier ENF-01 à ENF-08 et ENF-10 à ENF-12. Tester ENF-09 si assistant activé. | Toutes les exigences applicables passent. Toute défaillance critique bloque la recette ou l'activation conditionnelle. |

**MVP terminé** lorsque les sept stories Must et les trois parcours obligatoires sont démontrés, les tests V01 à V07 passent pour le périmètre actif et aucun défaut critique ne subsiste. Un défaut est critique s'il fausse un chiffre, laisse passer une source non admissible, expose une donnée saisie ou bloque un parcours obligatoire.

**Livrables de recette attendus ultérieurement.** Démonstrateur, inventaire des ressources retenues et droits, dictionnaire et preuves de versionnement, guide de relance et de restauration, rapport de recette avec mesures, dossier académique et, selon arbitrage, registre d'expériences ou rapport de qualité de l'assistant.
