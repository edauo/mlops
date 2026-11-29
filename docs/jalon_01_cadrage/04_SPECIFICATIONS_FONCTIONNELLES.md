# 04 — Spécifications fonctionnelles

La complexité est une estimation relative : F faible, M moyenne, E élevée. Les priorités s'appliquent à la première livraison proposée. **Won't** désigne un report hors de cette livraison.

## Module A — Observatoire économique

| ID et objectif métier | Entrées, données et dépendances | Sortie | Complexité · priorité | Critère d'acceptation |
|---|---|---|---|---|
| FON-A01 · Lire un indicateur sectoriel ou régional | Dimension et filtre disponibles, DATA-01 à DATA-05, FON-F01 à F04. | Valeurs, catégories, unité, territoire, définition, période et provenance. | M · Must sur une dimension validée | Avec deux observations comparables sur la dimension retenue, les valeurs correspondent à la version publiée. Les dimensions absentes sont signalées. |
| FON-A02 · Comparer les observations dans le temps | DATA-01/02/03/04/05, au moins deux dates et contrat homogène, FON-A01. | Série, écarts pertinents et annotation des ruptures. | M · Should | La comparaison est désactivée sur une rupture non harmonisée. Les dates manquantes sont visibles. |
| FON-A03 · Explorer les résultats | Table FON-A01 et, si disponible, FON-A02. | Tableau et graphique filtrables synchronisés. | M · Must | Les mêmes filtres donnent les mêmes valeurs dans les deux vues. La source et le millésime restent accessibles. |

## Module B — Comparateur multicritère

| ID et objectif métier | Entrées, données et dépendances | Sortie | Complexité · priorité | Critère d'acceptation |
|---|---|---|---|---|
| FON-B01 · Comparer des secteurs ou des régions | Catégories, période commune, DATA-01/02/05/06 et FON-A01. | Tableau par critère avec couverture et limites. | M · Could | Chaque rangée porte l'unité et le millésime. Une cellule manquante reste distincte de zéro. |
| FON-B02 · Expliquer un score pondéré | FON-B01, deux critères comparables au minimum, sens et poids saisis, DATA-11. | Score sur 100, contributions, valeurs brutes, sens, avantages et limites par critère. | E · Won't | À poids positifs ou nuls dont la somme vaut 100 %, la somme des contributions reproduit le score. Un critère à poids positif sans couverture commune bloque le score et affiche le motif. |

Pour FON-B02, normaliser chaque critère sur les alternatives comparées par min–max, inverser le sens pour un critère à minimiser, puis sommer les contributions. Un critère constant reçoit une valeur neutre de 50/100 et est indiqué comme non discriminant. Le score reste relatif aux alternatives choisies. Une donnée manquante n'entraîne aucune redistribution automatique des poids.

## Module C — Simulateur financier

| ID et objectif métier | Entrées, données et dépendances | Sortie | Complexité · priorité | Critère d'acceptation |
|---|---|---|---|---|
| FON-C01 · Chiffrer l'activité et le démarrage | Prix et coût variables unitaires, quantités mensuelles, charges fixes et investissement initial (DATA-09/10). | Saisie validée et tableau mensuel de chiffre d'affaires, coût variable, charges et résultat d'exploitation simplifié. | M · Must | Une quantité négative ou fractionnaire bloque la validation. Le cas CU-01 donne 12 000 MAD de chiffre d'affaires et 800 MAD de résultat avec 120 ventes. |
| FON-C02 · Identifier le seuil d'activité | Marge unitaire et charges fixes de FON-C01. | Seuil en ventes et chiffre d'affaires correspondant par mois. | F · Must | CU-01 donne 100 ventes. Une marge nulle ou négative affiche « marge unitaire insuffisante ». |
| FON-C03 · Comparer deux scénarios et tester une sensibilité | Deux versions des hypothèses, FON-C01/C02/C04, DATA-09/10. | Écarts de seuil, résultat et solde, ainsi que les entrées modifiées. La variation isolée sert de test de sensibilité. | M · Must | Modifier uniquement la charge fixe reproduit CU-04. Un delta de seuil indisponible conserve son statut. |
| FON-C04 · Visualiser les besoins de trésorerie | Solde initial, investissement à M0, flux, délais entiers de règlement, FON-C01, DATA-09/10. | Soldes M0 à M12, premier mois négatif si applicable, montant minimal du solde et flux restant à régler après M12. | M · Must | Test V03 du plan de validation, y compris une créance en fin d'horizon et un déficit à M0. |
| FON-C05 · Élargir le modèle financier | Données de dette, fiscalité, stocks et offres multiples, DATA-07/09. | Échéancier et comptes plus détaillés. | E · Won't | Une extension devra valider un dossier comptable de référence et documenter ses conventions avant publication. |

### Règles de calcul communes

- Devise MAD. Douze mois d'activité M1 à M12, précédés d'un mois M0. Prix unitaire, coût variable unitaire et charges fixes mensuelles constants par scénario. Quantité entière modifiable pour chaque mois. Prix strictement positif. Coût, charges, investissement et solde initial positifs ou nuls. Valeurs finies et saisies obligatoires validées avant calcul.
- Chiffre d'affaires = prix unitaire × quantité. Charges variables = coût variable unitaire × quantité. Résultat d'exploitation simplifié = chiffre d'affaires − charges variables − charges fixes. Avec une marge unitaire strictement positive, seuil en ventes = plafond des charges fixes divisées par la marge unitaire. Chiffre d'affaires au seuil = seuil en ventes × prix unitaire.
- Solde M0 = trésorerie initiale − investissement. Chaque mois suivant, prendre le solde précédent, ajouter les encaissements arrivés à échéance, soustraire les décaissements variables arrivés à échéance et payer les charges fixes du mois. Délais clients et fournisseurs entiers de 0 à 12 mois, chacun accepté ou saisi explicitement. Les flux dont l'échéance suit M12 sont affichés à part sans décaler artificiellement la clôture.
- Solde minimal et premier mois négatif évalués sur M0 à M12. Calcul décimal à partir des valeurs validées et arrondi au centime pour l'affichage. Donner la version des règles. Une valeur manquante ne devient pas zéro. Les entrées et la devise restent visibles lors de la comparaison.
- Le modèle est hors taxes et suppose une relation unitaire entre vente et coût variable. Les flux de financement, fiscalité, amortissement et stocks sont hors périmètre. Les résultats s'intitulent « simulation selon les hypothèses saisies ». Toute statistique publique reste dans le contexte consultable.

## Module D — Machine Learning

| ID et objectif métier | Entrées, données et dépendances | Sortie | Complexité · priorité | Critère d'acceptation |
|---|---|---|---|---|
| FON-D01 · Caractériser une évolution | Série harmonisée DATA-03/04/08, FON-A02. | Variation descriptive, saisonnalité éventuelle et trous de couverture. | M · Could | La méthode cite la période, la base et le traitement des ruptures. Les variations sur base nulle sont indisponibles. |
| FON-D02 · Évaluer une prévision expérimentale | DATA-08, contrat de série, coupe chronologique et baseline, FON-F02/F04/F05. | Objet et horizon prédits, métriques et décision de publication. | E · Could sous condition | Trois origines temporelles au minimum selon le protocole validé, baseline naïve ou saisonnière, jeu final réservé et erreurs par horizon. Publication expérimentale seulement si le modèle améliore la métrique principale pour l'horizon annoncé et si les contrôles de fuite passent. |
| FON-D03 · Quantifier l'incertitude | FON-D02 et erreurs hors échantillon. | Intervalles empiriques, couverture et largeur observées. | E · Won't | Une extension documente le niveau nominal, la couverture réelle par horizon et les situations où la calibration est insuffisante. |

## Module E — Assistant IA

| ID et objectif métier | Entrées, données et dépendances | Sortie | Complexité · priorité | Critère d'acceptation |
|---|---|---|---|---|
| FON-E01 · Interroger et expliquer les indicateurs | Question, indicateurs versionnés et documentation DATA-12, FON-A01/FON-E03. | Réponse en français avec définition, unité, période et périmètre. | E · Could sous condition | Une question hors couverture renvoie une réponse limitée aux preuves disponibles. Seuils ENF-09. |
| FON-E02 · Interpréter les simulations et appeler les calculs | Question et scénario avec consentement, DATA-09/10, FON-C01 à C04. | Explication et valeurs issues de l'outil versionné. | E · Won't | Toute réponse chiffrée reproduit le résultat du calcul et cite le scénario. L'outil accepte uniquement les paramètres validés. |
| FON-E03 · Retrouver des passages et citer les preuves | Corpus versionné agréé DATA-12, métadonnées FON-F04. | Extraits rattachés à une fiche, une ressource, une version et un passage. | E · Could sous condition | Chaque citation d'un chiffre pointe vers un passage qui étaye la formulation. Source absente : abstention sur ce chiffre. |

## Module F — Data Engineering et MLOps

| ID et objectif métier | Entrées, données et dépendances | Sortie | Complexité · priorité | Critère d'acceptation |
|---|---|---|---|---|
| FON-F01 · Acquérir les ressources admissibles | Fiches data.gov.ma, ressources et autorisation issues du futur audit, DATA-13. | Copie brute, manifeste avec identifiant, date et empreinte. | M · Must | Deux acquisitions aux octets identiques réutilisent l'identité de contenu. Source hors politique ou récupération échouée : publication bloquée. |
| FON-F02 · Contrôler et transformer | Copies brutes, dictionnaire, unités, nomenclatures, règles de qualité DATA-13. | Indicateurs normalisés et rapport de rejet. | E · Must | Un duplicat de clé, une rupture de schéma ou une conversion non autorisée bloquent la promotion. Les rejets ont un motif. |
| FON-F03 · Stocker et servir | Jeux versionnés, résultats de contrôle, FON-F01/F02. | Zones brute et préparée, publication active et historique. | M · Must | Le basculement expose une version complète. Une publication échouée conserve la précédente. |
| FON-F04 · Versionner et tracer | DATA-13, données brutes/préparées, transformations. | Version de données et de règles, empreintes et journal de provenance. | M · Must | Un résultat publié remonte à sa ressource, sa version et à la transformation. Rejeu reproductible. |
| FON-F05 · Suivre les expériences ML | Dataset versionné, paramètres, coupes et métriques, DATA-08, FON-D02. | Registre d'expériences et artefacts d'évaluation. | M · Should si expérimentation retenue | Une exécution est retrouvable par identifiant et rejouable avec la même coupe et les mêmes paramètres. |
| FON-F06 · Automatiser et surveiller | Pipeline et règles FON-F01 à F04, contraintes de cadence. | Exécution déclenchable, rapport par traitement, alerte et statut. | M · Must pour exécution reproductible et alerte · Should pour planification | Un échec injecté génère une alerte et conserve la version servie. Une relance est idempotente. |

La sélection des technologies dépendra de la taille réelle des ressources, de leurs formats, des exigences du cours et de l'environnement de démonstration.
