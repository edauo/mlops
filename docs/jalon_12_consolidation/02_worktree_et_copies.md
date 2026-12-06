# 12.2 — Worktree d’intégration

Le worktree dédié est `C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-integration`, branche `integration/j12-consolidation`, créé depuis `master` à `62f9023`. `master` et les cinq branches de livraison sont restés intacts.

Des copies indépendantes ont été faites dans ce worktree :

- `data/raw/` : 319 fichiers, 75 626 475 octets.
- `data/processed/` de la baseline, notamment les entrées CNSS/HCP/Financement et Gold.
- Snapshot Gold de référence : 15 fichiers, 257 444 666 octets.
- Artefacts spécialisés des quatre chantiers : 78 fichiers livrés, comparés à leurs sources par chemin relatif et SHA-256; aucun fichier manquant, supplémentaire ou différent.

Le champ `File` des 316 entrées locales du manifeste copié a été rendu relatif à `data/raw/`, afin que le build du worktree n’utilise pas les chemins absolus de `new-chat`. Les fichiers Raw n’ont pas été modifiés. Le SHA-256 de `fact_observation.csv` après build est identique au snapshot source.

Une `.venv` locale a été créée. L’installation des dépendances n’a pas abouti : `pypi.org` ne se résout pas. Les tests exécutés ont utilisé l’environnement déjà présent dans `new-chat`, sans le modifier.
