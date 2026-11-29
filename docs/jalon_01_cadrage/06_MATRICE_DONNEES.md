# 06 — Matrice des données et des preuves

Repérage du 19 novembre 2026. **Périmètre externe exclusif : data.gov.ma**, y compris pour le RAG et l'entraînement. Une ressource doit être publiée comme telle et rattachée à une fiche du portail. Une mention bibliographique seule est insuffisante. La politique applicable aux fichiers référencés mais hébergés sur un autre domaine reste à arbitrer.

| Statut | Signification |
|---|---|
| Confirmée au catalogue | Une fiche publiée ou indexée apporte la preuve précisée. L'exploitabilité des fichiers reste à vérifier. |
| Potentielle | Source, ressource, dimension ou contenu à identifier ou à vérifier. |
| Manquante pour MEI | Aucun jeu admissible repéré pour ce besoin précis à ce stade. |
| Saisie utilisateur | Valeur métier explicitement saisie. |
| Hypothèse | Convention ou paramètre de scénario explicitement accepté. |

| ID | Fonctionnalités et indicateurs | Temps et espace | Source et statut | Qualité et dépendances |
|---|---|---|---|---|
| DATA-01 | FON-A01/A02/A03, FON-B01/B02. Nombre d'entreprises déclarantes CNSS. | 2022. Région administrative et secteur décrits. Croisement des deux dimensions à établir. | **Confirmée au catalogue** · [CNSS 2022, version indexée](https://data.gov.ma/data/fr/dataset/entreprises-declarantes-aupres-de-la-cnss-en-2022?activity_id=bf881822-abf1-4c56-a793-d4bad9e195d3). La page courante a renvoyé 403 à l'ouverture directe. | Vérifier accès, licence, nomenclatures, couverture et totaux. Population limitée aux déclarants de la source. |
| DATA-02 | FON-A01/A02/A03, FON-B01/B02. Nombre d'entreprises déclarantes CNSS. | 2021. Région et secteur décrits. | **Confirmée au catalogue, version historique** · [CNSS 2021](https://data.gov.ma/data/dataset/repartition-du-nombre-des-entreprises-declarantes-aupres-de-la-cnss-en-2021?activity_id=1ff0fa15-41da-43b4-b6dd-0f5f464629bc). | Relier à DATA-01 uniquement après rapprochement des définitions et catégories. Deux millésimes ne démontrent pas une tendance stable. |
| DATA-03 | FON-A01/A02/A03, FON-D01/D02/D03, FON-E01. IPC base 100 en 2017. | Mensuel annoncé sur I4166. Période exacte et couverture géographique à établir. | **Confirmée au catalogue** · [IPC mensuel, HCP](https://www.data.gov.ma/data/fr/dataset/data_i4166), avec classeurs de données et de métadonnées annoncés, et [autre fiche IPC](https://data.gov.ma/data/fr/dataset/data_i3981) indexée avec le mot-clé villes. | Vérifier fréquence, révisions, bases, recouvrement et territoires. Les mots-clés seuls ne prouvent pas l'existence d'une série par ville. |
| DATA-04 | FON-A01/A02/A03, FON-D01. PIB en volume et contribution à la croissance. | National. Fréquence et période à vérifier. | **Confirmée au catalogue** · [Comptes nationaux, MEF](https://data.gov.ma/data/fr/dataset/comptes-nationaux-pib-en-volume-et-contribution-a-la-croissance), ressource XLS annoncée. | Contrôler dates, base, prix constants et unité. Aucune ventilation régionale à partir de chiffres nationaux. |
| DATA-05 | FON-A01/A02/A03 et FON-B01/B02. Population, emploi, activité ou valeur ajoutée régionale. | Région, annuel ou recensement. | **Potentielle** · fiches HCP ou MEF à identifier sur data.gov.ma. | Harmoniser frontières, concepts, catégories et dénominateurs. |
| DATA-06 | FON-B01/B02. Dénominateurs et statistiques de créations ou de stocks d'entreprises. | Région ou secteur, même période selon le critère. | **Potentielle** · producteurs à identifier sur data.gov.ma. | Créations, stock et déclaration désignent des populations distinctes. Jointure DATA-01/02/05 seulement si le ratio est défini. |
| DATA-07 | CU-03 et FON-C05. Demande, loyers, marges, coûts détaillés et concurrence directe d'un projet. | Activité, zone de chalandise, lancement ou mois. | **Manquante pour MEI**. | Aucun paramètre automatique. Les hypothèses économiques restent saisies dans le périmètre du modèle. |
| DATA-08 | FON-D01/D02/D03 et FON-F05. Série historique homogène. | Fréquence fixe, territoire stable, fenêtres temporelles suffisantes. | **Potentielle** · DATA-03 en première piste. | Contrôler profondeur, ruptures et coupes temporelles séparées. |
| DATA-09 | FON-C01 à C05 et FON-E02. Prix, coût, volume, charges, investissement, solde et délais. | Projet, M0 à M12, géographie facultative. | **Saisie utilisateur**. | Champs obligatoires et contrôles FON-C01. |
| DATA-10 | FON-C01 à C04 et FON-E02. Horizon, conventions et écarts de scénario. | Projet et mois. | **Hypothèse** · conventions versionnées, écarts choisis par l'utilisateur. | Afficher délais et hypothèses. Exemples fictifs réservés aux tests et à l'aide. |
| DATA-11 | FON-B02. Poids, sens et normalisation. | Comparaison à périmètre et période communs. | **Saisie utilisateur** pour poids et sens. **Hypothèse** pour la normalisation. | Poids total de 100 %, conservation des unités et valeurs brutes. Dépend DATA-01/02/05/06. |
| DATA-12 | FON-E01/E03. Définitions, méthodologie et documents. | Période et géographie de l'indicateur. | **Potentielle** · documentation du portail, métadonnées annoncées de DATA-03. | Contrôler licence, version, passage probant et rattachement à l'indicateur. |
| DATA-13 | FON-F01/F02/F03/F04/F06. Catalogue, droits, versions et contrôles. | Ressource, lot et instant. Périmètre hérité du jeu. | **Potentielle** pour les métadonnées externes complètes. Métadonnées opérationnelles générées lors des jalons ultérieurs. | Consigner IDs fiche et ressource, URL, date d'accès, producteur, licence, schéma, population, période, empreinte et version de transformation. |

## Ordre proposé pour le futur audit

1. Examiner DATA-01 pour une lecture sectorielle ou régionale. Une seule coupe peut suffire si le millésime est accepté et la dimension comparable.
2. Examiner DATA-02 si le pilote exige du temporel. Approuver une règle d'harmonisation avant tout rapprochement.
3. Examiner DATA-03 comme repli de contexte macroéconomique, sous validation du changement de parcours. L'IPC reste extérieur aux hypothèses financières.
4. Contrôler licences, accès, couverture, dictionnaires, périodes, jointures et reproductibilité avant de sélectionner une ressource.

Le repérage documentaire s'arrête aux fiches et métadonnées accessibles. La lecture des fichiers, les valeurs manquantes et les jointures feront partie du Jalon 2 après validation.
