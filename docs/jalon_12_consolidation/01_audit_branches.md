# 12.1 — Audit préalable

- Dépôt principal : `new-chat`, `master`, baseline `62f902353872dca5a92abfe45a4db5dcbf6f0e3f`; état propre à l’audit.
- Les branches Market, Construction, Sector, Environment et Assistant étaient propres et partageaient cette baseline comme ancêtre commun.
- Commits observés : Market `cff007c577227e84c997e7323c426715f1a7c9a0`; Construction `e9615635ce9375c43eafbf10304722b75e26cf5e`; Sector `ec570ff3c113f8674dec841ae8536eb59204a547`; Environment `b6f47745434d571a8c90a62fa2b7830d5e0b4980`; Assistant `7c4914cabbba61565333209e846b6a542117b2a9`.
- Aucun changement concurrent n’était présent dans les worktrees au moment de l’audit. Aucun worktree de livraison n’a été supprimé.
- Les quatre branches data ajoutent des parseurs et leurs rapports/tests; Environment ajoute `xlrd` au groupe `pipeline` et au lock. Les cinq ajoutent le même `parsers/__init__.py`, collision résolue pendant les fusions.
- Artefacts ignorés recensés : environnements Python, caches `__pycache__`/pytest, Raw, sorties Silver et Gold. Les sorties livrées sont décrites dans `04_artifacts.md`.
- Ressources observées : 54,6 GB libres sur C:. Python 3.14.6 est disponible. `pytest` et les dépendances applicatives sont disponibles dans l’environnement existant de `new-chat`; `xlrd` et DVC ne le sont pas.

Les fichiers ignorés n’ont pas été supprimés. Aucun conflit potentiel autre que le fichier d’initialisation partagé n’a été identifié par les listes de changements.
