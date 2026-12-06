# Jalon 10 — Data Modeling / Gold

## Architecture et règle de publication

Le Gold réutilise PostgreSQL, déjà moteur analytique de l’application (`infrastructure/migrations/004_gold.sql`). Les faits spécialisés CNSS sont conservés séparément par domaine, période, ressource, SHA-256, feuille et ligne. Les tables Silver ne sont pas converties automatiquement en mesures : l’audit certifie leur parsing uniquement, pas leurs clés, unités, bases, univers ou additivité. Elles sont inscrites dans `gold.stg_silver_inventory`, sans accès via les vues publiées.

La priorité est explicite : mêmes ressource + empreinte + feuille + ligne = même origine ; les sorties spécialisées priment sur Silver parce qu’elles fournissent des indicateurs, périodes, valeurs, unités et statuts. Les observations de plusieurs ressources restent séparées, même si elles partagent libellé et période : aucune révision/doublon sémantique n’est écrasé sans preuve métier. Les statuts `REVIEW` sont exclus ; la source brute et ses sorties demeurent intactes. Totaux, catégories et composantes ne sont jamais additionnés entre faits. La mesure de dépenses et le nombre de bénéficiaires d’une prestation sont deux indicateurs, sur la même ligne source.

## Modèle

Dimensions : période (`frequency`, début/fin), géographie (`level`, nomenclature), secteur (`scheme`), indicateur (`definition`, mesure, agrégation, périodicité et statut), source (`dataset_id`, `resource_id`, URL data.gov.ma, fichier, hash, feuille), et catégorie (axe de population/produit tel qu’extrait). La table de faits porte un grain natif source-ligne et des clés dimensionnelles. `gold.v_observation`, `gold.v_series_time` et `gold.v_compare_region_sector` ne montrent que `CANDIDATE`.

Le contrat BI/ML/RAG expose valeur brute et numérique, unité, dates, fréquence, libellé et type de mesure, dimensions non harmonisées, source et locator. Toute comparaison doit fixer indicateur, unité, fréquence, nomenclature, population et statut ; cette version ne fait pas d’agrégation implicite.

## Couverture et exclusions

Les 20 thèmes et l’inventaire feuille par feuille sont dans `gold.stg_silver_inventory` et `coverage.json`. Le manifeste confirme que les ressources `Data` et `Metadata` ont des `ResourceID` distincts mais partagent le même `DatasetID`. Le rapprochement exige une paire unique dans le dataset, le titre exact, et la concordance SHA-256 des deux fichiers. Le `ResourceID` Data reste la source de la valeur et le `metadata_resource_id` est conservé dans l’audit HCP. Les 22 séries candidates se répartissent selon leur domaine source : chômage 6 746, PIB 2 221, inflation 343 574 observations. Les 6 séries `REVIEW` restent en quarantaine.

Les sorties HCP chômage, PIB et inflation proviennent des transformations spécialisées candidates validées par le manifeste ; les bases 2007/2014/2017/2018, les unités nominales/volume et les fréquences mensuelles/trimestrielles/annuelles restent dans des indicateurs et périodes distincts. Les 123 tables Silver (209 731 lignes) sont inventoriées par domaine et grain observé ; elles ne sont pas publiées automatiquement, car l’audit des colonnes les marque `unknown/unvalidated source column`. La construction seule représente 138 025 lignes et 26 tables Silver sans dictionnaire sémantique validé. Financement (40 lignes), entreprises, immobilier et les autres domaines restent staging/quarantaine jusqu’à validation des unités, bases, fréquences, additivité et clés. Les lignes CNSS `REVIEW`, les 19 téléchargements différés et les feuilles sans grain certifié sont exclus des vues publiées. Aucun téléchargement externe n’est effectué.

Le total précédent de 290 candidats consolidés correspond à 316 observations CNSS examinées moins 26 lignes `REVIEW`; les 223 faits Gold sont le sous-ensemble ayant passé les règles de grain et de publication. Le build enrichi ajoute 352 541 observations HCP réparties entre chômage, PIB et inflation, sans recompter les faits CNSS.

## Reproduction et validation

Depuis la racine `new-chat`, générer le catalogue CSV avec `.venv\Scripts\python.exe -m app.data_pipeline.gold`. `build_report.json` et `coverage.json` décrivent le build local courant ; `run_report.json` est réservé à un chargement SQL réussi et peut refléter une exécution précédente. Après disponibilité PostgreSQL, appliquer les migrations avec `.venv\Scripts\python.exe -m app.migrate`, puis lancer `.venv\Scripts\python.exe -m app.data_pipeline.gold --run`. Les requêtes d’exemple sont dans `docs/jalon_10_data_modeling/queries.sql`.

La session locale a refusé les sockets vers `127.0.0.1:55432` (PostgreSQL) et `127.0.0.1:8003` (API), et Docker Compose ne pouvait pas joindre le moteur Docker. Le build CSV hors ligne et les tests ciblés sont disponibles ; chargement SQL, clés étrangères en base et requêtes API réelles restent à exécuter lorsque ces services sont accessibles. `build_report.json` marque explicitement la base comme non chargée. Aucun secret n’a été généré ou modifié.
