# 13 — Préparation du classeur HCP sur le chômage

Le classeur « Taux de chômage par sexe et région » suit une préparation distincte de la source CNSS. Le traitement produit un tableau long, une empreinte SHA-256 et un rapport qualité. Il ne modifie jamais le classeur d'entrée.

## Exécution locale

Depuis la racine du dépôt :

~~~powershell
.\.venv\Scripts\python.exe -m app.data_pipeline.unemployment --input C:\Users\mouad\Downloads\i_i3287_data.xlsx
~~~

Les résultats sont écrits sous data/interim/hcp_unemployment/ :

- candidate_long.csv : une ligne par milieu, région, sexe et année, avec la cellule Excel d'origine ;
- quality_report.json : contrôles, empreinte de la source et décision du gate.

## Règles de préparation

| Cas | Traitement |
|---|---|
| Tiret, tiret cadratin ou cellule vide | Valeur numérique null, statut missing, marqueur conservé dans le rapport. |
| Nombre entre 0 et 100 | Valeur préservée comme taux en pourcentage. |
| Valeur égale à zéro | Zéro préservé, statut review_required ; aucune conversion automatique. |
| Valeur non numérique ou hors plage | Contrôle bloquant. |
| Clé milieu/région/sexe dupliquée, couverture ou en-têtes inattendus | Contrôle bloquant. |

Le gate renvoie REVIEW_REQUIRED tant que les zéros signalés ou la provenance binaire ne sont pas levés. Il n'écrit alors aucun fichier validated.csv et ne lance aucun chargement PostgreSQL.

## Limites avant ingestion

Le fichier local fourni est associé à la fiche de catalogue officielle https://www.data.gov.ma/data/fr/dataset/data_i3287, mais son empreinte ne peut pas être comparée au binaire téléchargé depuis le portail dans cet environnement. Le rapport marque donc la provenance du binaire comme non vérifiée. Pour une ingestion reproductible, l'acquisition doit utiliser directement une ressource officielle data.gov.ma et conserver le manifeste de téléchargement.

Le schéma PostgreSQL actuel représente les faits CNSS (région ou secteur, effectif entier, période unique). Il ne représente pas encore les faits HCP (milieu, région, sexe, année, taux décimal). La préparation HCP ne charge donc rien dans les tables analytiques existantes. La prochaine étape de modélisation devra ajouter un schéma de faits adapté, après validation des métadonnées HCP et de la signification des cellules signalées.
