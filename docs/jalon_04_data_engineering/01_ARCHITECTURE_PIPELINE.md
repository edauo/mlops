# 01 — Architecture du pipeline

```mermaid
flowchart TD
    A["Ressource officielle CNSS 2022"] --> B["RAW · XLSX et manifeste SHA-256"]
    B --> C["STAGING · CSV avec localisation des cellules"]
    C --> D{"Contrôles qualité"}
    D -->|PASS ou WARNING| E["VALIDATED · CSV standardisé"]
    D -->|FAIL| F["Rapport du lot et données brutes préservées"]
    E --> G["ANALYTICS · PostgreSQL"]
    G --> H["Contrôle après insertion et rapport"]
```

**État initial.** Cadrage J1, audit J2 et socle J3 présents. PostgreSQL 17 et asyncpg établissent le chemin de stockage. Les migrations SQL sont gérées par `app.migrate`. Le dépôt ne contenait aucun XLSX brut versionné ni traitement d'ingestion. Le candidat CNSS 2022 était conditionnel. Le XLSX original a été récupéré et inspecté pendant le Jalon 4. Prefect et le remote local DVC reprennent les choix du Jalon 3.

RAW conserve les octets. STAGING isole un relevé technique par exécution. VALIDATED représente une version canonique avant insertion. ANALYTICS expose les seules versions dont un chargement a été confirmé. Les dossiers d'acquisition et de validation sont adressés par empreinte. Une exécution échouée reste consultable et peut être relancée.
