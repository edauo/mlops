# Rapport de reprise — Jalon 3 Beyond Numbers

Date : 9 décembre 2026  
Worktree : `work-unified`  
Branche : `integration/beyond-numbers-unified`

## Accès et préservation

Le dossier Windows autorisé par la session est accessible. La racine Git effective est `C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-unified`. Aucun changement d’ACL ni contournement du sandbox n’a été effectué. La session n’expose pas de sélecteur permettant d’ajouter une autre racine; l’accès courant au dossier autorisé suffit pour ce travail.

Les worktrees sources n’ont pas été modifiés. Le lot du Jalon 3 est enregistré dans le commit `1f5711157ef8ea72394c90e72a5f1760d21d7e35` (`Jalon 3: finalize unified launcher and Gold validation`). Il comprend le timeout SQL, `scripts/Start-BeyondNumbers.ps1` et `scripts/jalon_13_candidate_validation.ps1`.

## Vérifications exécutées dans cette reprise

- Les deux scripts PowerShell passent l’analyse syntaxique.
- Le script candidat a créé un PostgreSQL 17 isolé, chargé les 833 471 faits et exécuté le contrôle d’intégration. Résultat : zéro doublon de grain, zéro source orpheline, zéro ligne REVIEW publiée, sept endpoints Gold contrôlés et `/health` en état `ok`.
- Le cluster temporaire a été arrêté et supprimé par le script. Aucun répertoire `work/j12c-pg-*` n’est resté après son exécution.
- Le port PostgreSQL habituel `127.0.0.1:55432` ne répond pas. Le lanceur `App` a donc interrompu son démarrage avec un message d’indisponibilité/configuration; l’API et Streamlit n’ont pas été lancés. Aucun service de remplacement n’a été démarré.

Un avertissement Starlette/httpx concernant `TestClient` est apparu pendant le contrôle. Il n’a pas empêché sa réussite.

## Résultats antérieurs conservés au dossier

Le bilan de l’exécution précédente rapporte 17 fichiers Gold conformes au manifeste, 833 471 faits conformes au SHA-256, restauration DVC et synchronisation vers le remote de transfert réussies, 23 bases SQLite intègres, et un catalogue de 154 runs pilotes plus 10 runs pédagogiques avec artefacts vérifiés. Les tests MLOps précédemment lancés ont donné 22 réussites. Ces contrôles ne sont pas tous rejoués dans cette reprise; le contrôle PostgreSQL/FastAPI ci-dessus, lui, a été rejoué.

## Limites restantes

La connexion directe PyPI n’a pas abouti lors de l’exécution précédente car le nom d’hôte ne se résolvait pas. L’environnement candidat fonctionne avec 219 dépendances verrouillées copiées depuis l’environnement existant et `pip check` avait réussi. Orange3 n’est pas installé; son verrou vise Python 3.12 tandis que l’environnement courant utilise Python 3.14.6. Docker n’a pas pu joindre son moteur, aucun serveur Kubernetes n’était disponible, et PostgreSQL applicatif habituel sur le port 55432 est arrêté.

Le démarrage complet de l’application sur le PostgreSQL habituel reste donc à vérifier lorsque ce serveur sera disponible.
