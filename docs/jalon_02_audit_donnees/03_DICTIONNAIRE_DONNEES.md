# 03 — Dictionnaire de données

Les champs ci-dessous décrivent les cellules observées. Les noms techniques et les types sont proposés pour la future ingestion. Le format des valeurs sous-jacentes dans les binaires reste à vérifier.

| Champ proposé | Origine observée | Type cible et unité | Contrôle |
|---|---|---|---|
| `millesime` | En-tête du bloc CNSS et fiche source | Entier, année civile | Concordance avec la fiche et le bloc. |
| `dimension` | Titre du bloc | Enum région ou secteur | Affecter une seule dimension par observation. |
| `categorie_source` | Colonne A des blocs de détails | Texte, libellé d'origine | Non vide, unique à l'intérieur du bloc. Préserver les accents et le libellé source. |
| `effectif_declarants` | Colonne B | Entier supérieur ou égal à 0, entreprises déclarantes | Valider le format numérique, préserver les zéros et distinguer les valeurs invalides ou absentes. Ne pas agréger une ligne de total avec le détail. |
| `part_affichee_pct` | Colonne C, entête « EN% » | Pourcentage affiché, point de pourcentage | Contrôler sur le total du bloc. Préserver la précision d'affichage et calculer les taux au besoin à partir du nombre et du dénominateur qualifiés. |
| `type_ligne` | Distinction détail et « Total » | Enum | Sortir les totaux de la table de faits et les conserver comme preuves de contrôle. Écarter les lignes de titre et les séparateurs. |
| `ressource_id`, `feuille`, `ligne_excel` | Page de ressource et coordonnées Excel | UUID CKAN, texte, entier | Retracer toutes les valeurs jusqu'à la cellule ou au bloc d'origine. |
| `statut_observation` | Règle de préparation proposée | Enum | Distinguer observé, manquant, supprimé si signalé, et hors couverture. Un effectif observé à zéro garde le statut observé. |

**Clé candidate de publication** : millésime, dimension et identifiant de catégorie dans une version de la ressource. En l'absence d'identifiants stables en colonne A, le libellé source sert de clé locale au bloc. La normalisation interannuelle demande une table de correspondance versionnée.

Le grain de DATA-01 observé est année × région. Le grain DATA-02 est année × secteur pour le tableau sectoriel, avec une table distincte année × région. La présence de libellés géographiques et sectoriels dans un classeur ne prouve pas que les effectifs sont ventilés simultanément par les deux dimensions.

**IPC et PIB.** L'IPC a une fréquence mensuelle et une base annoncée de 100 en 2017. Le contrat éventuel année-mois × territoire × groupe exige une preuve de grain dans le fichier. Le PIB relève des comptes nationaux. Les colonnes, clés, périodes observées et unités exactes de sa ressource restent à qualifier.
