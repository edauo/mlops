# Audit sécurité

## Mesures présentes

- Le fichier .env est ignoré par Git et Docker; le Dockerfile ne copie pas le dépôt entier.
- Les ports hôte Docker sont liés à 127.0.0.1, sans publication publique.
- Les services Docker tournent sous l'utilisateur non-root du Dockerfile.
- PostgreSQL est séparé en rôles de migration/admin, lecture applicative (SELECT) et écriture pipeline (SELECT/INSERT/UPDATE/REFERENCES, sans DELETE, sans création de rôle ou base).
- Les paramètres de requête SQL sont liés; les fragments d'axe SQL sont issus de Literal/valeurs contrôlées. Le LLM ne produit pas de SQL.
- Les URLs de source RAG et snapshots sont limitées en HTTPS aux hôtes data.gov.ma.
- Le middleware génère X-Request-ID et journalise méthode, chemin, statut et durée sans corps ni query string. Les erreurs inattendues ne journalisent que le type d'erreur.
- Les champs secrets Pydantic utilisent SecretStr; le front-end ne reçoit ni clé LLM ni mot de passe.

## Limites et précautions d'exploitation

- Les rôles least-privilege sont définis par migrations, mais n'ont pas été appliqués à une base active dans cet environnement.
- Compose passe les secrets par variables d'environnement; un administrateur Docker local peut inspecter la configuration des conteneurs. Protéger .env et l'accès au poste.
- Les utilisateurs de base sont fixes: mei_admin, mei_reader et mei_writer. Une base préexistante avec d'autres rôles requiert une migration opérée avec son administrateur.
- Aucun scan CVE automatisé n'a été exécuté: pip-audit et Docker ne sont pas disponibles. pip check ne signale pas de dépendance incohérente.
- Ruff n'est pas installé. Les tests et compileall ont été exécutés.
- Aucun déploiement public, CORS permissif, collecte d'authentification ou service de télémétrie n'a été ajouté.
