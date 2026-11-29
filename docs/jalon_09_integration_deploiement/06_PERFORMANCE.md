# Performance

## Micro-mesures relevées

Machine locale, processus Python 3.14, index officiel courant de 22 passages:

| Opération | Échantillons | p50 | p95 | Maximum | Remarque |
|---|---:|---:|---:|---:|---|
| Simulation déterministe, service Python, entrées synthétiques de benchmark | 50 | 0,348 ms | 0,367 ms | 0,435 ms | Hors transport HTTP |
| Recherche RAG après chargement du processus | 50 | 0,787 ms | 0,945 ms | 49,068 ms | Le maximum inclut vraisemblablement le chargement à froid |
| Endpoint simulation FastAPI | 1 | — | — | 40,33 ms | Requête locale incluant transport HTTP |
| GET assistant/status | 1 | — | — | 53,04 ms | Vérifie aussi la disponibilité locale Ollama |
| GET ml/status | 1 | — | — | 1,87 ms | Fichier de statut local |
| Réponse réelle Ollama + RAG | 1 | — | — | 41 244 ms | Mesure unique, non représentative d'un percentile |

Une requête ultérieure à l'assistant d'observation a pris 14 198 ms au total, avec le snapshot DVC et Ollama. Le healthcheck PostgreSQL a répondu 503 après environ 2 023 ms; cette latence mesure le timeout d'une dépendance indisponible, pas les performances d'une base saine.

Un second démarrage de benchmark a observé un premier appel RAG à 43,861 ms, cohérent avec un coût de chargement initial. Le test n'isole pas le CPU GPU ni la consommation mémoire.

## Non mesuré

PostgreSQL étant indisponible, aucune latence représentative des requêtes observatoire/comparateur n'a été mesurée. Aucun build Docker n'a permis de mesurer l'empreinte ou la mémoire des conteneurs. La disponibilité du LLM local peut faire varier fortement la latence; aucune optimisation de modèle n'est décidée sur un échantillon unique.

Reproduction: python scripts/benchmark_components.py --repetitions 50; ajouter --live-llm pour un seul appel réel au fournisseur configuré.
