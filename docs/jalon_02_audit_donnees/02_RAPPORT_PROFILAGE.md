# 02 — Rapport de profilage

Date des contrôles : **19 novembre 2026**. Le registre indique la licence ODbL affichée pour les ressources repérées. Les mesures chiffrées ci-dessous portent sur les plages réellement lues dans les aperçus, à partir des relevés et du script joints.

| Ressource | Preuve d'accès | Périmètre effectivement observé |
|---|---|---|
| DATA-01 · CNSS 2022 | Fiche actuelle, page ressource et aperçu Excel accessibles. L'aperçu annonce un onglet. | Onglet « Nbre des entreprises déclarates », bloc régional A4:C17, dont 12 détails A5:C16 et total en ligne 17. |
| DATA-02 · CNSS 2021 | Fiche actuelle, page ressource et aperçu Excel accessibles. | Onglet « Nbr des entreprises déclarantes », région A14:C17 partielle, secteur A22:C33 complet dans la vue consultée. |
| DATA-03A/B · IPC mensuel | Fiche et pages des deux ressources ouvertes. | Métadonnées de catalogue : collecte mensuelle, base 100 en 2017, national et local, villes, divisions et groupes de produits annoncés, période 2017-01-01 à 2026-08-31. Colonnes, unités de détail et cellules des classeurs non établies. |
| DATA-04 · PIB en volume | Fiche, page ressource et lien XLS repérés, aperçu indisponible, téléchargement web renvoyant HTTP 403. | Aucun onglet ni millésime observé. Taille et format indiqués dans le registre proviennent du catalogue. |

## Mesures sur les plages lues

| Ressource et plage de détails | Détails | Libellés en double | Valeurs critiques vides | Effectifs nuls ou négatifs | Total de contrôle | Parts affichées |
|---|---:|---:|---:|---:|---|---|
| DATA-01 · région, A5:C16 | 12 | 0 | 0 | 0 | Somme 316 038, égale à B17 | Somme 100 %. Les 12 parts correspondent à l'arrondi à l'unité. |
| DATA-02 · secteur, A23:C32 | 10 | 0 | 0 | 0 | Somme 295 125, égale à B33 | Somme 99 %. Les 10 parts correspondent à l'arrondi à l'unité. |
| DATA-02 · région, A14:C16 | 3 | 0 | 0 | 0 | Somme partielle 51 639. B17 affiche 295 125 pour toutes les régions du tableau. | Somme partielle 18 %. Les 3 parts correspondent à l'arrondi sur le total affiché. |

Aucun marqueur de suppression n'a été observé dans les cellules relevées. Une catégorie hors couverture ne se déduit pas des blancs de présentation : entêtes, séparateurs et rangées de total sont hors des observations détaillées. Les compteurs ne portent pas sur les zones non lues. Le total de 2021 se répète dans les tables régionale et sectorielle, ce qui confirme le risque de double comptage en cas d'addition des deux vues. Les 99 % du bloc sectoriel 2021 résultent de l'arrondi des parts, avec un total d'effectifs exact.

**Contrôle métier CU-05.** Sur DATA-01, B12 publie **102 595** pour Grand Casablanca-Settat et B6 **45 621** pour Rabat-Salé-Kénitra. Même population définie par la source, même unité, même millésime et même tableau. Les effectifs documentent des entreprises déclarantes auprès de la CNSS. Ils ne mesurent ni la demande locale ni la part de marché d'un commerce.

## Accès et reproductibilité

Les tests de téléchargement ont échoué à fournir un fichier accessible dans l'espace de travail. En ligne de commande, la résolution DNS de `data.gov.ma` et `www.data.gov.ma` a échoué (curl 6). Les clics sur les ressources CNSS et IPC n'ont livré aucun binaire local vérifiable. L'essai de l'action publique CKAN `datastore_search` sur les UUID CNSS et IPC n'a pas produit de réponse exploitable via l'accès web disponible. L'appel `package_show?id=data_i4166` sur `data.gov.ma` a renvoyé HTTP 403 via cet accès. Ces échecs concernent les moyens d'accès testés. L'aperçu Excel constitue une voie distincte qui a effectivement affiché les données CNSS.

**Bilan des fichiers.** Zéro binaire récupéré et contrôlé localement. Deux classeurs inspectés partiellement via l'aperçu, dont deux blocs de données complets à l'intérieur des zones lues. Trois autres ressources identifiées au niveau de la fiche ou de la page ressource. Les tailles réelles, empreintes SHA-256, formules et contrôles de l'ensemble des feuilles restent à établir.
