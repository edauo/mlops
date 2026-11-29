# Validation du Jalon 9

## État vérifié dans cet environnement

- Code compilé; tests: 45 réussis, 2 ignorés.
- pip check: aucun conflit de dépendance.
- Compose: YAML analysé avec PyYAML, cinq services déclarés. Docker CLI absent; image et Compose non exécutés.
- PostgreSQL sur 127.0.0.1:55432: no response; pg_ctl indique aucun serveur projet actif.
- FastAPI natif: /api/assistant/status et /api/ml/status répondent 200; /health et /api/indicators renvoient 503 en raison de PostgreSQL.
- Streamlit natif: / et /_stcore/health répondent 200.
- Assistant: requête d'observation réellement exécutée via fallback snapshot DVC officiel data.gov.ma; provenance signalée. La sortie numérique française a été retestée avec groupement par espace. Recherche RAG et simulation mesurées.
- Simulation API: HTTP 200, résultat central avant impôt 12000.00 MAD avec les entrées de test synthétiques.
- DVC: cache et remote local en synchronisation.
- Sécurité: .env ignoré par Git; rôles least-privilege codés mais migrations non appliquées à une base active.

## Décision

**Jalon 9 partiellement préparé, déploiement non validé.** L'intégration applicative, le rôle de secours DVC et la procédure d'exploitation sont prêts et les services natifs répondent. Le manque de Docker et de PostgreSQL actif empêche de certifier l'image, les migrations, la persistance, le pipeline chargé dans PostgreSQL et les parcours analytiques branchés sur la base.

## Conditions de clôture

Après installation de Docker Desktop et disponibilité de trois secrets distincts, exécuter le guide d'exploitation, vérifier l'état healthy de postgres/backend/frontend, lancer le pipeline officiel, reconstruire DVC/RAG, puis tester lecture d'indicateur, comparaison descriptive, simulateur, sources, état ML et redémarrage avec volume conservé. Un score multicritère et une prédiction ML doivent rester masqués tant que leurs données/modèles ne sont pas disponibles.
