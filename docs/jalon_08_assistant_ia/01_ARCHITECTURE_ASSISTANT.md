# Architecture de l'assistant

## Décision

L'assistant est une orchestration hybride. Le routage et les règles de sécurité sont déterministes; PostgreSQL fournit les observations; les services Python existants exécutent comparaisons et simulations; la recherche documentaire interroge un index local; le LLM local ne fait que rédiger et vulgariser les éléments reçus.

Interface Streamlit → API FastAPI → routeur explicite → PostgreSQL, RAG local, simulateur Python ou statut ML → Ollama Qwen 2.5:3b → contrôle numérique → réponse.

## Capacités et périmètre réel

- Recherche d'observations et de métadonnées CNSS par région ou secteur pour 2022.
- Comparaison descriptive des valeurs observées pour une même dimension et une même période.
- Explication documentaire des passages disponibles dans l'instantané de données et leurs métadonnées.
- Simulation financière déterministe sur hypothèses expressément jointes par l'utilisateur.
- Consultation du statut ML: aucun modèle validé n'est disponible, donc aucune prévision n'est servie.
- Question hors périmètre: clarification et rappel des capacités disponibles.

## Fournisseur

Configuration active: Ollama local à 127.0.0.1:11434, modèle qwen2.5:3b. Le modèle 7B dépassait le délai applicatif de 45 secondes dans l’environnement validé; le modèle 3B installé répond en quelques secondes sur les parcours testés. Le LLM n'est pas considéré comme source économique. Un fournisseur OpenAI-compatible est paramétrable, sans clé codée; aucun appel distant ni aucune clé ne sont nécessaires au fonctionnement local.

## Sessions

Streamlit envoie les douze derniers tours. L'API conserve aussi un cache borné à 100 sessions par processus, sans persistance. Un redémarrage efface cet historique. Aucun prompt interne, secret ou identifiant de base de données n'est renvoyé par l'API.

## Limites

Le moteur lexical TF-IDF n'est pas un embedding sémantique dense. La recherche ne peut compenser l'absence de rapports textuels réellement présents dans le corpus. Les données régionales et sectorielles sont des marges indépendantes; elles ne doivent jamais être croisées comme une table région × secteur.
