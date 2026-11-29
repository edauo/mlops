# 05 — Décision proposée pour le MVP

## Recommandation

**Retenir DATA-01, tableau régional CNSS 2022, comme candidat principal pour CU-05.** Il permet de répondre à la question « Comment les entreprises déclarantes auprès de la CNSS se répartissaient-elles entre les régions en 2022 ? ». L'aperçu montre 12 catégories et un total cohérent. Le test de vérification du parcours utilise Grand Casablanca-Settat et Rabat-Salé-Kénitra avec le libellé, le millésime 2022, l'effectif, la population couverte et le lien source visibles.

**Verdict : admissible sous conditions.** La comparaison est démontrée dans l'aperçu. L'intégration exige la copie brute contrôlée, une empreinte, une lecture reproductible et l'acceptation explicite d'une photographie historique pour le pilote. Le titre doit identifier la population CNSS et l'année. Le millésime ne peut servir d'indicateur courant du marché.

| Usage | Verdict | Conséquence |
|---|---|---|
| CU-05 régional CNSS 2022 | Admissible sous conditions | Première fiche d'indicateur, avec données brutes qualifiées, acceptation du millésime et provenance versionnée. |
| Comparaison sectorielle 2021 | Admissible sous conditions | Alternative historique vérifiée dans l'aperçu, à condition que la date réponde au besoin et que le brut soit qualifié. |
| Analyse secteur × région, score multicritère | Non admissible avec les preuves actuelles | Aucune ventilation croisée, ni ensemble d'au moins deux critères harmonisés démontré. |
| Évolution CNSS 2021–2022 | Non vérifiée | Trois libellés régionaux appariés sur le relevé partiel. Définitions et couverture complète restent à contrôler. |
| Repli IPC mensuel | Non vérifié | Candidat macroéconomique. Requiert le profilage des données et un accord pour changer la question du pilote. |
| Prévision sur CNSS 2021–2022 | Non admissible | Deux millésimes repérés ne permettent pas trois origines de validation et un test indépendant sur ces données. |
| Prévision sur IPC | Non vérifiée | La période annoncée couvre 116 mois calendaires théoriques. Confirmer une série mensuelle homogène d'IPC, ses trous et révisions, puis vérifier une prévision à un mois avec référence naïve/saisonnière, trois origines au minimum et un test final réservé. Aucun entraînement réalisé. |
| Assistant et corpus | Admissible sous conditions pour les définitions courtes vérifiées | Fiches et définitions du portail citables. Classeur de métadonnées IPC à ouvrir et qualifier pour les réponses méthodologiques. Aucun corpus suffisant pour activer un assistant n'est démontré. |
| Simulateur | Admissible indépendamment des données publiques | Prix, volumes, coûts, charges, investissement, solde et délais proviennent de l'utilisateur. Les conventions sont documentées au Jalon 1. |

## Conditions de passage et décisions

1. **Accepter l'usage historique du millésime 2022.** Si la décision pilote exige un contexte plus récent, choisir une autre ressource du portail ou évaluer l'IPC comme repli après contrôle de son fichier.
2. **Récupérer et qualifier le binaire primaire.** Conserver la copie brute, date, octets et SHA-256. Vérifier l'extraction des 12 lignes, le total, les types, le périmètre, l'attribution et les conditions de redistribution. Tant que ce contrôle est ouvert, la préparation de l'ingestion reste incomplète.
3. **Confirmer les obligations ML, MLOps et IA.** Un ML obligatoire demande une série réellement qualifiée et un protocole temporel compatible avec les attentes du cours.
4. **Valider tout changement de parcours.** Si la CNSS n'est pas intégrable ou pertinente et que le repli n'est pas qualifié, l'observatoire reste non validé pour mise en œuvre. Un MVP centré sur le simulateur change le périmètre et requiert une décision du porteur.

**État du Jalon 2.** Rapport et sélection conditionnelle soumis pour validation. La comparaison régionale est démontrée par l'aperçu, tandis que la qualification de bout en bout du fichier brut reste bloquée. Le passage au Jalon 3 dépend de l'accord explicite et des conditions applicables au périmètre retenu.
