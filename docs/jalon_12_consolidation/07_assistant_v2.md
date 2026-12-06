# 12.7 — Assistant IA V2

La branche `feature/assistant-v2` (commit `7c4914c`) est fusionnée. Les rapports `10_REFACTOR_V2.md` et `11_BENCHMARK_V2.md` sont conservés dans `docs/jalon_08_assistant_ia/`.

La V2 utilise la référence Gold locale, un plan de requête structuré, des calculs déterministes, une mémoire conversationnelle et un contrôle des chiffres. Le smoke test du chantier a observé 365 654 faits et les valeurs CNSS 2021/2022 attendues.

La compatibilité avec le Gold de référence a été vérifiée par les tests de contrat Gold/API. L’accès aux nouveaux domaines n’est pas vérifié car ils restent hors du Gold certifié. Six tests unitaires Assistant ont passé; l’exécution s’est arrêtée au premier test de réponse réelle en raison d’un blocage prolongé. Les tests de benchmark utilisent des réponses LLM simulées et ne mesurent pas un fournisseur réel. Aucune réponse de benchmark n’a été codée en dur dans le service.
