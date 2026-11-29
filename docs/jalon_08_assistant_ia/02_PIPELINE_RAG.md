# Pipeline RAG

## Sources autorisées

L'entrée du pipeline est data/mlops/observations.csv, snapshot versionné par DVC depuis PostgreSQL. Chaque ligne transporte le lien catalogue et la ressource HTTPS de data.gov.ma, l'identifiant de dataset et de ressource, la version, le SHA-256, le producteur, la licence, la période, la cellule d'origine et la version de transformation.

Le constructeur rejette toute URL de catalogue ou ressource dont l'hôte n'est pas data.gov.ma ou www.data.gov.ma, ou dont le schéma n'est pas HTTPS. Aucun fichier local de documentation, site web tiers ou corpus général n'est indexé.

## Transformations

app.assistant.rag convertit uniquement les observations qualifiées avec statut observed et valeur non vide en passages textuels traçables. Une définition est ajoutée si le snapshot contient une définition issue des métadonnées. Les champs identifiants accompagnent chaque passage. Les identifiants sont des SHA-256 déterministes.

Le découpage vise 500 caractères avec un chevauchement de 60 caractères. Pour l'instant, les cellules courtes produisent un seul passage. La vectorisation est locale avec TF-IDF unigrammes/bigrammes et similarité cosinus. C'est une recherche lexicale, pas une compréhension sémantique garantie.

## Artefacts et reproductibilité

- Corpus: data/rag/corpus.jsonl
- Index: outputs/rag/index.joblib
- Pipeline: étapes rag_corpus puis rag_index de dvc.yaml
- Reconstruction: python -m app.assistant.rag build-corpus, puis build-index

Le corpus courant contient 22 passages issus d'un seul dataset CNSS 2022 et de deux ventilations indépendantes. Le snapshot actuellement fourni ne contient pas de définition explicite de l'indicateur; les passages n'en inventent pas.

## Contrôle des sources

Le backend renvoie, séparément de la réponse générée, les URL catalogue et ressource, la période, le localisateur, la version et l'empreinte. L'interface rend les liens officiels consultables. Une absence de passage pertinent doit conduire à reconnaître l'absence de preuve, pas à compléter par une connaissance externe du LLM.
