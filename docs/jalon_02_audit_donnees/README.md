# MEI — Jalon 2 · Audit et sélection des données

**19 novembre 2026 · Audit remis pour validation.** Les extraits de deux classeurs CNSS ont été inspectés dans l'aperçu du portail. La sélection proposée pour CU-05 est le tableau régional CNSS 2022, sous réserve du millésime et d'une ingestion vérifiable à partir du fichier brut. Le classement par secteur à l'intérieur d'une région demeure non démontré.

| Livrable | Contenu |
|---|---|
| [01 — Inventaire](01_INVENTAIRE_SOURCES.csv) | Fiches, identifiants CKAN, liens directs, licence affichée et niveau de preuve. |
| [02 — Profilage](02_RAPPORT_PROFILAGE.md) | Vérifications exécutées, résultats et limites d'accès. |
| [03 — Dictionnaire](03_DICTIONNAIRE_DONNEES.md) | Colonnes observées, contrat minimal proposé et contrôles avant publication. |
| [04 — Couverture et jointures](04_COUVERTURE_ET_JOINTURES.md) | Comparaisons défendables et résultats du contrôle partiel de correspondance. |
| [05 — Décision MVP](05_DECISION_MVP.md) | Candidat, conditions de passage et arbitrages. |
| [Relevés CNSS](preuves/releves_cnss.csv) | Transcription d'audit des cellules visibles, avec leurs lignes Excel. |
| [Contrôle des relevés](preuves/Verifier-Releves.ps1) | Rejoue les mesures effectuées sur la transcription. |

## Rejouer l'audit

1. Ouvrir les URL de la colonne `apercu_url` du registre et contrôler les plages précisées dans le rapport. Le classeur y est rendu par la visionneuse intégrée au portail. Les chiffres proviennent de la ressource data.gov.ma à laquelle pointe cette visionneuse.
2. Depuis ce dossier, exécuter `pwsh -NoProfile -File ./preuves/Verifier-Releves.ps1`. Les sorties distinguent les deux blocs lus entièrement dans l'aperçu du sous-ensemble régional de 2021.
3. Pour reproduire la récupération brute, télécharger chaque `telechargement_url` avec un navigateur ou avec `curl.exe --location --fail --output <fichier> <URL>`. Conserver ces fichiers séparément du dossier de relevés. Vérifier que le contenu ouvert est bien un classeur, calculer la taille en octets et lancer `Get-FileHash -Algorithm SHA256 -LiteralPath <fichier>`. Reporter les preuves dans le registre après récupération.
4. Pour terminer le contrôle d'intégration, relire tous les onglets du binaire, comparer les valeurs au relevé, puis contrôler la zone sectorielle 2022 et les noms de catégories 2021. Le script d'audit recalcule les contrôles sur les relevés visuels. Une lecture automatique des binaires reste à effectuer.

Les champs de taille réelle et de SHA-256 restent vides pour les binaires indisponibles. Les termes de réutilisation devront être vérifiés pour les livrables redistribués. Les relevés indiquent le producteur CNSS, la ressource et les lignes exactes au moyen du registre.


## 06 — Audit catalogue CKAN (collecte partielle)

Le rapport [06 — Audit CKAN partiel](06_AUDIT_CKAN_PARTIEL.md) distingue le constat local du blocage réseau. L’inventaire dédupliqué disponible est [CSV](06_INVENTAIRE_CKAN_PARTIEL.csv) / [JSON](06_INVENTAIRE_CKAN_PARTIEL.json). Le collecteur reproductible `collecte_catalogue_ckan.py` interroge exclusivement l’API officielle, pagine jusqu’au total annoncé, contrôle `success`, les identifiants et changements de total, et crée des sorties horodatées sans écraser les fichiers. Une erreur réseau précise est affichée sans produire de faux résultat.

La collecte complète a été exécutée le 4 décembre 2026 : 741/741 jeux, HTTP 200, `success=true`. Le CSV/JSON présentent la sélection par ressource; le rapport note que le téléchargement des binaires a échoué par DNS dans cet environnement. La commande PowerShell proposée dans le rapport permet la reprise locale sans écraser les données présentes.
