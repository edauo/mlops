# 09 — Risques techniques

| Risque | Effet | Traitement |
|---|---|---|
| Boucle locale bloquée | Les connexions SQL et HTTP restent indisponibles pour la recette. | Rejouer la procédure sur un environnement autorisant la boucle locale. |
| Dépendance au réseau des paquets | Installation de Ruff et exécution Compose non garanties dans la session. | Préparer les roues compatibles et les images officielles avant une recette hors ligne. |
| Source CNSS brute indisponible | Aucune publication économique dans l'observatoire. | Récupérer le fichier officiel, mesurer son empreinte, profiler et valider le millésime. |
| Rôle PostgreSQL local partagé entre migration et backend | Droits trop étendus pour une exposition au-delà du pilote. | Créer un rôle applicatif restreint au moment du déploiement partagé. |
| Versions ML et échéances du cours | Risque de dispersion. | Confirmer les exigences et différer les outils qui ne soutiennent pas la recette. |
| Persistance locale | DVC et MLflow peuvent perdre leurs artefacts si le dossier de travail disparaît. | Sauvegarder les stores avant les premières expériences ou versions de référence. |
