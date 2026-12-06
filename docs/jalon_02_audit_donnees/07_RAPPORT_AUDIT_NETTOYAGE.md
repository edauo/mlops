# Jalon 2 — Profilage, audit qualité et préparation

Audit local exécuté le 2026-12-04. Aucune collecte réseau. `data/raw` est resté intact.

## Contrôles exécutés

- 20 thèmes; 317 fichiers métier (26 CSV, 47 XLS, 244 XLSX), 75,430,458 octets.
- 270 fichiers lus; 585 tables/feuilles profilées; 11 tables préparées; 573 en quarantaine.
- 2 groupes de fichiers à empreinte identique; 91 groupes de noms semblables à comparer comme versions.
- Manifeste: 335 lignes, statuts {'OK': 316, 'FAILED': 19}. Manifeste exclu des données métier.

## Limites et erreurs

- Les fichiers `.xls` sont comptés et empreintés, mais non ouverts: aucun lecteur compatible n’est installé. Ils restent en quarantaine.
- Le suivi DVC préexistant de `data/processed` n’a pas pu être recalculé: DVC réclame le verrou de dépôt dans `C:/ProgramData/iterative/dvc/Cache`, inaccessible dans cet environnement. Le descripteur DVC existant a été laissé intact.
- Les en-têtes sont détectés par heuristique et les classeurs à titres/en-têtes multi-lignes sont mis en quarantaine; ne pas interpréter leurs CSV de sortie comme des tables validées.
- Les valeurs manquantes ne sont pas imputées; les zéros sont conservés. Seuls espaces périphériques, marqueurs explicites de manquant et nombres non ambigus sont normalisés.
- Périodes, unités, géographies et secteurs sont des indices extraits des colonnes, non des clés validées métier. Aucun rapprochement de granularités n’est effectué.

### Fichiers non lus

- `Agriculture/Activités_sectorielles___Agriculture_et_pêche_c48a2803-52e4-4fde-890f-0f30cf5ad7ae.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Agriculture/Activités_sectorielles___Agriculture_et_pêche_f95f35fc-b6f4-405d-ad69-05e16ebd5aa3.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Agriculture/Agriculture_et_pêche_783ce4b0-0f63-46d4-a593-1f517d9c5856.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Assurances/Indicateurs_Assurances_2011_1da4fe39-891d-4574-a52a-cbe1aca6247b.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `CNSS/Liste_des_agences_CNSS_ab5017f8-0529-49a3-8518-8a814522e804.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Construction/Indicateurs_BTP_2011_78bf5324-31fe-4249-8e6d-70dd378e80b4.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Education/Etablissements_de_formation_des_cadres-Formation_pédagogique_2014_a29e2041-1ce6-46e6-89cc-0b343fca6f12.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Education/Etablissements_de_formation_des_cadres-Formation_scientifique_et__3e5d7eed-180d-49b1-a67c-b3ffb04306e0.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Education/Etablissements_de_formation_des_cadres-Formation_économique_jurid_71725f87-8d6a-42ae-8d75-cbe2f9bd773b.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Education/Liste_des_établissements_publics_de_l_enseignement_collégial__201_c9598629-cf29-42eb-882e-90f4cbc4579e.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Education/Liste_des_établissements_publics_de_l_enseignement_primaire__2013_df6bb4cc-b694-4520-9637-69700e52817f.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Education/Liste_des_établissements_publics_de_l_enseignement_qualifiant__20_e9016d20-be2e-4fbf-9166-d316ab162deb.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Education/Universités_Marocaines_2014_35f13300-a1db-4d64-8af0-bbe619e0a2f1.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Energie/Activités_sectorielles_-Energie_et_eau_687c1eaa-effd-43da-9abd-18c6c7562ada.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Energie/Activités_sectorielles_-Energie_et_eau_ecd09913-94b6-49b0-9de1-895d767b70da.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Energie/Indicateurs_énergie_2011_9c189455-cdeb-485b-8b1e-acceda0baaec.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Financement/Corps_diplomatique_et_consulaire_accrédité_au_Maroc_60eac0ec-6b84-41b2-96fc-0889d8432236.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Financement/Monnaie_et_crédit_98d63795-db21-4958-8f1d-a3493fad2a8e.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Budget_de_fonctionnement_et_d_équipement_de_la_commune_AIT_MELLOU_3054be66-e8cb-47ad-b14c-6030731bf2c9.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Budget_de_fonctionnement_et_d_équipement_de_la_commune_AIT_MELLOU_6e131a95-75e8-4f5f-b66f-9bb99308e48f.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Budget_de_l_Etat_des_années_2012_et_2013_d72061a1-cee5-4b7b-9a17-fd056e57b935.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Dette_573e33b7-dcd6-462e-90d5-97c570b15823.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Dette_57e2d576-b3de-4df6-aae6-9ddc00eae14c.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Dette_publique_2011_4c999a49-667a-4ce7-acab-828a670ba154.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Finances_publiques_bd7ee6ca-a1de-47f6-8d86-8f7723c585d3.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Finances_publiques_f8dbf80e-872d-489f-9a4a-6d073e1c90fc.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/La_répartition_des_dépenses_du_Budget_Général_par_Région_2011_193ed636-c196-4fc8-8fff-20a019d7847b.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Répartition_des_dépenses_du_budget_général_de_l_Etat_par_Administ_03d8e497-e794-4957-9567-8999034e3e05.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Répartition_des_dépenses_du_budget_général_de_l_Etat_par_Code_Fon_686b807d-9252-4153-8dc2-7ad5e3d4d793.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Répartition_des_dépenses_du_budget_général_de_l_Etat_par_code_fon_ed13ac4a-4e81-4ee8-b951-395fc0b3dad2.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Répartition_des_dépenses_du_budget_général_de_l_Etat_par_code_éco_4ab5a108-1b01-4cd3-b02c-652deeb6eb41.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Répartition_des_dépenses_du_budget_général_de_l_Etat_par_code_éco_d3168f76-27a4-4600-9d2f-a0c5a62a380b.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Répartition_des_dépenses_du_budget_général_de_l_Etat_par_région_2_e51dba97-0f53-4329-9e96-1abc85fac879.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Répartition_des_dépenses_du_budget_général_par_administration_201_23b367a0-4dd6-4844-b69e-4c197ceb781a.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Finances_Publiques/Séries_annuelles_et_trimestrielles_relatives_à_la_dette_extérieur_0f000be8-5238-49c5-92bc-9cd88ed705df.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `HCP_Chomage/Activité__emploi_et_chômage_6dab86cc-8cb3-4e22-8629-a024e8ed1b76.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `HCP_Chomage/Solde_budgétaire__taux_d_intérêts_et_taux_de_chômage_-_Environnem_66957e42-52a8-4aa3-9a6a-4c719fb47ffd.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `HCP_Chomage/Solde_budgétaire__taux_d_intérêts_et_taux_de_chômage_-_Environnem_81b60abe-d3a4-46c1-8d90-a53248e9d57a.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `HCP_Inflation/Inflation_et_cours_internationaux_-_Environnement_International_2775e105-fb05-4972-890b-2d82b3c7db25.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `HCP_Inflation/Inflation_et_cours_internationaux_-_Environnement_International_6a901a75-28ce-4d87-bad7-cf79fef78e56.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `HCP_PIB/Comptes_Nationaux__PIB_en_volume_et_contribution_à_la_croissance_824ab1dc-8bb6-4206-bbb4-39ef07399de7.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `HCP_PIB/PIB_au_prix_courant_2011_ab8960c5-61e4-4b53-ab4c-95c4589598c2.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Industrie/Activités_sectorielles_-_Mines_69e692de-6ddf-4bc4-ab88-0190cc1d8e9b.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Industrie/Activités_sectorielles_-_Mines_8725bab4-0685-405d-8e49-923bc0b9db62.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Tourisme/Indicateurs_tourisme_2011_337535fc-ddfb-47ee-b788-1735f1d92c4e.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Tourisme/Liste_des_établissements_d_hébergement_touristique_93d15f0b-671a-4007-9054-0bab4cde32c9.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)
- `Transport_Logistique/Indicateurs_du_transport_2011_c225be74-70c2-4abc-8bae-e65033508f11.xls` — unsupported_legacy_xls: lecteur .xls absent (xlrd/LibreOffice non disponible)

## CNSS 2022

Ressource `d00ae7d1-67d3-4e90-99ab-2db35c58f810`: 1 fichier brut trouvé; SHA-256 concordant avec le manifeste.
Le CSV historique existe: True. Un miroir de travail dédié existe: True.
Le fichier brut thématique est hors du chemin brut canonique de Jalon 4. Le CSV historique n'a pas été remplacé.

## Règles et reprise

Chaque table lisible sans ambiguïté produit un CSV UTF-8 sous `data/processed/generic/<thème>/<sha256>/<table_id>.csv`. Le CNSS est extrait avec le contrat validé existant vers un miroir isolé `data/processed/cnss/<UUID>/<sha256>/...`; le CSV historique reste intact. Les tables ambiguës et XLS sont en quarantaine logique (inventaire seulement). Les fichiers sont déterministes, conservés par empreinte source, et un manifeste raw-vers-processed documente chaque transformation.

Les fichiers CSV/JSON de cet audit détaillent chaque ressource et chaque feuille, les empreintes, l'encodage/délimiteur, types, cellules manquantes, doublons, périodes candidates, clés potentielles et raisons de quarantaine.
