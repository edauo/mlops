# 01 — Architecture générale

```mermaid
flowchart TD
  S["data.gov.ma"] -.-> P["Ingestion et validation futures"]
  P -.-> F["Fichiers bruts, versions DVC"]
  P -.-> D["PostgreSQL"]
  U["Streamlit"] --> A["FastAPI"]
  A --> D
  A -.-> C["Analyse et simulation"]
  D -.-> L["ML et suivi MLflow"]
  D -.-> R["RAG et explications"]
  C -.-> R
```

Les liaisons en pointillé décrivent des capacités futures. Le Jalon 3 livre l'interface d'état, le backend, la migration, la configuration locale et les commandes de recette.

L'ingestion future conservera les octets bruts, validera provenance et schéma, préparera les données puis promouvra une version complète en transaction. PostgreSQL conserve les dimensions, observations et métadonnées. Prefect est prévu pour l'orchestration ultérieure. Les traces techniques restent hors des hypothèses confidentielles du simulateur.

L'analyse future lit les dimensions vérifiées. La simulation utilise un contrat séparé pour les hypothèses privées. Le ML dépend d'une cible et d'une profondeur qualifiées. Le RAG dépend d'un corpus data.gov.ma qualifié et de preuves rattachées. L'interface actuelle interroge uniquement `GET /health`.
