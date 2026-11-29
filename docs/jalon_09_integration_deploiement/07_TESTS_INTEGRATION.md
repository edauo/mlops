# Tests d'intégration

## Exécution

La dernière suite complète: **45 réussis, 2 ignorés**, avec un avertissement Starlette/httpx indiquant une future dépréciation du TestClient. python compileall passe sur app, frontend et scripts. pip check retourne « No broken requirements found ». DVC status confirme que cache et remote local sont synchronisés.

## Parcours testés

- Simulation: contrat Pydantic, calculs de scénarios, UI et micro-benchmark.
- Machine Learning: endpoint de statut, NO_GO_MODEL_TRAINING, aucun chiffre prédit.
- Assistant: tests API/contrat, observation et comparaison via le snapshot officiel DVC, LLM Ollama sur questions documentaires/ML, repli déterministe, contrôle des chiffres.
- Sources: URLs de réponse et passages contrôlés sur data.gov.ma.
- Erreur service: FastAPI répond 503 au healthcheck et à /api/indicators si PostgreSQL est absent; le contrat n'expose pas le mot de passe.
- Interface: GET / et /_stcore/health répondent 200; tests AppTest ciblés réussis.
- Redémarrage: démarrage natif manuel vérifié; cycle Docker Compose non exécuté.

## Parcours non validés en base réelle

Consultation indicateur et comparaison directement depuis PostgreSQL, persistance après redémarrage du volume, application des migrations 001–003, flux ETL réel et healthchecks Docker restent à exécuter après installation de Docker et disponibilité d'une base. Le parcours ML demandé « résultat validé » n'est pas applicable: aucun modèle n'est validé.
