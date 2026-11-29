# 07 — Risques et limites

La vraisemblance et l'impact sont des appréciations qualitatives de cadrage. Un risque bloquant suspend le périmètre concerné jusqu'à preuve ou arbitrage.

| ID | Risque, vraisemblance et impact | Signal | Mesure et décision | Responsable proposé |
|---|---|---|---|---|
| R-01 | Données insuffisantes, inaccessibles ou obsolètes. Élevée · bloquant pour A. | Aucun jeu admissible avec deux observations comparables sur une dimension utile. | Examiner DATA-01 puis le repli autorisé. Afficher le millésime. Soumettre tout changement de parcours à validation. | Données et produit |
| R-02 | Définitions ou découpages incompatibles. Élevée · fort. | Catégories ou populations non harmonisables. | Documenter les correspondances, marquer les ruptures et bloquer les jointures non justifiées. | Données |
| R-03 | Historique ML trop court. Élevée · fort pour D. | Trois origines de validation et un test final indépendant infaisables. | Limiter l'usage à la description et soumettre un livrable pédagogique alternatif. | ML |
| R-04 | Prévisions trompeuses. Moyenne · fort. | Fuite temporelle ou résultat inférieur à la baseline. | Protocoles chronologiques, mesure par horizon et blocage de la publication expérimentale. | ML et qualité |
| R-05 | Hallucination ou citation non probante. Élevée · fort si E. | Chiffre inventé ou source absente. | Corpus autorisé, preuve vérifiable, abstention et ENF-09 avant activation. | IA et qualité |
| R-06 | Interprétation économique incorrecte. Élevée · fort. | Assimilation des déclarants à toutes les entreprises ou de l'IPC aux coûts. | Afficher définition, unité et millésime. Recetter les libellés et les contresens fréquents. | Métier |
| R-07 | Simulation prise pour une prédiction. Élevée · fort. | Scénario de référence pris comme futur probable. | Afficher hypothèses près des résultats, identifier leur provenance et tester la compréhension. | Produit |
| R-08 | Recommandation financière prescriptive. Moyenne · fort. | Prescription de crédit, placement ou investissement. | Limiter le produit à la lecture documentée et aux effets de scénarios. Prévoir une revue métier et juridique avant une diffusion commerciale. | Produit |
| R-09 | Complexité technique excessive. Élevée · fort. | Multiplication des formats, outils ou modules. | Livrer d'abord une seule ressource qualifiée et les parcours critiques. Introduire les briques en fonction des preuves et obligations. | Architecture |
| R-10 | Dépassement du calendrier. Élevée · fort. | Must incomplet au gel ou obligation de cours incompatible. | Fixer une date de gel, suivre dépendances et capacités en revue, arbitrer le périmètre et l'ordre de livraison. | Pilotage |
| R-11 | Licence ou hébergement incompatible. Moyenne · bloquant pour le jeu. | Licence ou preuve de publication indéterminée, hôte externe non approuvé. | Enregistrer la preuve de publication et les conditions de réutilisation. Exclure la ressource jusqu'à décision. | Données et produit |
| R-12 | Confidentialité des données saisies. Moyenne · fort. | Montants dans les journaux ou transmis à un tiers. | Mode session, revue des journaux et contrôle des transferts. Consentement avant extension IA. | Architecture et qualité |
| R-13 | Trésorerie ou seuil erroné. Moyenne · fort. | Confusion entre CA et encaissement, seuil arrondi vers le bas ou créance omise. | Utiliser des cas calculés à la main incluant marge nulle, déficit à M0 et échéance après M12. | Métier et qualité |

Si aucun jeu n'est qualifié, l'observatoire demeure bloqué. Un simulateur autonome constituerait alors un changement de périmètre soumis à validation. Une obligation de livrer du ML ou de l'IA générative dès la première livraison déclenche un nouvel arbitrage académique et technique.
