# 04 — Modèle de données

| Table | Clé et intégrité |
|---|---|
| region, sector | Code primaire et libellé. |
| observation_period | ID, paire unique granularité–date et contrôle des débuts de périodes. |
| indicator | Code primaire, définition, libellé et unité. |
| source_resource | UUID ressource, UUID dataset CKAN, producteur, licence et URL data.gov.ma. |
| dataset_version | FK vers la ressource, SHA-256, taille, date de récupération et version de transformation. Unicité de la combinaison ressource–empreinte–transformation. |
| observation | FK vers version, période, indicateur et dimensions facultatives. Le tuple du grain est unique même avec des valeurs NULL. Statut cohérent avec valeur, provenance représentée par une coordonnée ou un bloc source. |

L'index indicateur–période supporte les futures lectures. Pour la CNSS régionale 2022, le secteur est NULL. Pour une table sectorielle, la région est NULL. Un croisement n'est permis que sur preuve du grain réel. Une valeur observée peut être zéro. Le statut hors couverture relève de la requête et ne génère aucune observation fictive.

Le SQL est explicite, versionné et appliqué en transaction avec verrou et registre d'empreintes. Alembic reste pertinent si le projet adopte un modèle SQLAlchemy. Le contrôle d'hôtes dans le schéma s'ajoute aux futurs contrôles d'URL et de redirection dans l'ingestion.
