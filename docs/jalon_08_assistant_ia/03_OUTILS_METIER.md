# Outils métier

| Outil | Entrée | Traitement | Sortie / preuve |
|---|---|---|---|
| Catalogue | Demande d'indicateur ou de disponibilité | SELECT explicite, PostgreSQL lecture seule par connexion applicative | Métadonnées, dimensions et provenance |
| Observation | Dimension et entité reconnue | Requête paramétrée à travers facts; seule la période observée la plus récente est retenue | Valeur, unité, année, cellule et ressource |
| Comparaison | Au moins deux entités de même dimension | Même indicateur et période; comparaison descriptive des valeurs | Tableau de valeurs avec provenance |
| Simulation financière | ScenarioRequest Pydantic joint par l'utilisateur | Réutilisation de run_scenarios; aucun chiffre économique externe | Hypothèses et trois scénarios déterministes |
| Statut ML | Question de prévision/modèle | Réutilisation du statut ML du Jalon 7 | État expérimental et message « aucun modèle validé » |
| RAG | Question documentaire | Recherche TF-IDF dans l'index autorisé | Passages et références vérifiables |

Le LLM ne génère ni SQL ni formules. Les requêtes sont écrites dans le code, et les paramètres utilisateur ne sont jamais interpolés comme instructions SQL. Les analyses croisées région-secteur ne sont pas offertes car les deux marges disponibles ne fournissent pas de jointure observée.

Les simulations sont optionnelles dans le chat. Sans hypothèses jointes, aucun résultat n'est calculé; l'assistant demande de renseigner les entrées financières. Les valeurs initiales visibles dans le formulaire sont des valeurs d'exemple utilisateur, pas des données officielles.
