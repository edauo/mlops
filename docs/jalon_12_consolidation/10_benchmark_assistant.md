# 12.10 — Benchmark Assistant

Le jeu `tests/test_assistant_benchmark.py` couvre huit classes de scénarios avec des réponses LLM simulées; les prompts originaux exacts n’étaient pas présents dans les livraisons. Les mesures V1 rappelées dans le rapport V2 (Qwen 8/8 HTTP, 7 fallbacks; Gemini 7/8 HTTP, 6 fallbacks et un timeout) sont des références antérieures, pas des résultats de cette intégration.

Au moment de l’intégration, `http://127.0.0.1:11434/api/tags` n’était pas joignable. Qwen 2.5 3B n’a donc pas été exécuté. Aucune clé Gemini n’était configurée; Gemini n’a pas été appelé. Les prompts T01–T08 et les questions sur les nouveaux domaines n’ont pas été mesurés auprès d’un fournisseur réel. Latence fournisseur, disponibilité, taux de fallback après fusion et qualité de génération restent non mesurés.

Les tests locaux de benchmark n’ont pas terminé dans le temps disponible; aucune valeur n’est présentée comme une génération réelle. Aucun ancien journal JSON brut T01–T08 n’a été trouvé dans la branche de référence examinée.
