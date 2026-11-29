# Validation du Jalon 8

## Périmètre livré dans le code

- Routeur /api/assistant avec statut et contrat chat Pydantic.
- Orchestration outillée, service LLM local Ollama ou compatible, réponses de repli.
- RAG lexical local avec contrôle strict de provenance data.gov.ma.
- Outils structurés d'observation/catalogue, de comparaison, de simulation et de statut ML.
- Page conversationnelle Streamlit, historique de session, sources cliquables, formulaire facultatif d'hypothèses.
- Étapes DVC de préparation du corpus et de l'index.
- Tests unitaires et API ciblés.

## État de preuve

Le corpus contient 22 passages construits depuis le snapshot versionné par DVC; l'index contient 22 passages. La recherche locale retrouve l'observation publiée pour Casablanca-Settat. Les tests ciblés exécutés: 7 réussis.

La base PostgreSQL était arrêtée au début de la validation. Le redémarrage du cluster a échoué car le processus PostgreSQL n'a pas pu ouvrir les sockets d'écoute (permission denied sur loopback). En conséquence, l'export de fraîcheur depuis PostgreSQL, l'API branchée à la base, Streamlit dans le navigateur et la conversation réelle LLM restent à vérifier dans un environnement où les services peuvent écouter sur leurs ports. Ne pas confondre le corpus/index local et une recette de bout en bout.

## Verdict

**Implémentation préparée, validation de bout en bout non acquise.** Les critères de conception et les tests ciblés passent; l'accès runtime à la base et l'échange réel avec le LLM ne sont pas démontrés. Le jalon ne doit être considéré comme validé qu'après démarrage des services puis réussite des parcours région, comparaison, simulation avec hypothèses, question ML sans modèle et question sans données.

## Limites connues

- Une seule ressource officielle chargée, une seule période (2022), aucune définition explicite dans le snapshot courant.
- Recherche TF-IDF lexicale, sans embeddings denses ni corpus de rapports.
- Détection d'intention par règles, pas de compréhension robuste des reformulations.
- Historique éphémère, non partagé entre workers.
- Aucune prévision ML validée.

## Vérifications d'intégration réalisées

- FastAPI actif sur 127.0.0.1:8003; GET /api/assistant/status = 200, Ollama et l'index disponibles.
- GET /api/ml/status = 200 et confirme NO_GO_MODEL_TRAINING, sans prédiction.
- GET /health = 503 car PostgreSQL sur le port configuré 55432 est indisponible.
- Conversation documentaire RAG réelle: réponse générée par Ollama, références vers data.gov.ma.
- Conversation ML réelle: réponse générée par Ollama, sans annoncer de valeur prédictive.
- Conversation financière avec hypothèses: calcul central effectué par le service existant; repli déterministe activé après indisponibilité LLM.
- Streamlit actif sur 127.0.0.1:8503; la racine retourne HTTP 200. Le test AppTest vérifie la page de l'assistant avec un faux backend contrôlé.
- Suite complète: 41 réussis, 2 ignorés; une alerte Starlette/httpx sur une future dépréciation du TestClient.

Le port 5432 répond à pg_isready, mais la connexion applicative a été fermée pendant la négociation. Le cluster propre au projet sur 55432 n'a pas pu démarrer. Les parcours réels d'observation/comparaison restent donc non validés.


## Revalidation de l’interface conversationnelle — 25 novembre 2026

Cette revalidation remplace les constats d’indisponibilité runtime ci-dessus pour l’environnement local actuel. Elle valide l’accès au chat et les parcours testés, sans déclarer toutes les capacités de Beyond Numbers validées.

- Navigation vérifiée par Streamlit AppTest: la page « Assistant IA », `st.chat_input`, le bouton « Nouvelle conversation » et l’historique sont présents. Aucun `st.exception` n’a été relevé. Le test avec `?page=Assistant%20IA` ouvre directement la page.
- Cinq tours exécutés depuis le champ de chat, dans la même session: disponibilité des données, secteurs comparables, évolution agricole, suivi sur le secteur industriel, puis aide à la simulation. Les cinq réponses ont été générées par Ollama `qwen2.5:3b`; les sources et outils étaient affichés. Le suivi industriel a utilisé l’observation industrielle et signalé l’absence de série temporelle.
- Comparaison réelle de Grand Casablanca-Settat et Rabat-Salé-Kénitra: outil `official_data_comparison`, une source data.gov.ma, aucune erreur d’interface.
- Simulation avec hypothèses jointes: outil `deterministic_finance_simulator` exécuté; le contrôle numérique a remplacé le texte LLM par un résultat déterministe et l’interface l’a identifié comme repli.
- Le routage RAG a été déclenché pour une question documentaire; l’index est présent. Une question générale de méthodologie n’a cependant retourné aucun passage pertinent. Le corpus courant reste limité aux 22 passages du jeu CNSS 2022.
- `GET /health`, `/api/assistant/status`, `/_stcore/health` et le lien direct du chat ont répondu HTTP 200. PostgreSQL et Ollama étaient disponibles; aucun modèle ML validé n’est disponible.
- Le cluster local utilise le modèle `qwen2.5:3b`. Le modèle `qwen2.5:7b` a atteint le délai de génération de 45 secondes lors des essais; il a été remplacé dans la configuration locale.
- Edge a été lancé sur le lien direct. La capture headless est restée sur le squelette de chargement Streamlit; elle ne constitue pas une preuve visuelle complète. La vérification de la page et des interactions repose donc sur Streamlit AppTest et les réponses observées dans cet environnement.

### Limites qui restent

- Une seule ressource CNSS 2022 est chargée; aucune évolution temporelle ne peut être calculée.
- Le RAG est lexical et son corpus est étroit; une demande documentaire hors de ces passages doit recevoir une absence de preuve.
- Le comparateur conversationnel fournit une comparaison descriptive; il ne règle pas les pondérations multicritères.
- Les réponses de repli restent nécessaires quand la validation numérique rejette une génération LLM; l’interface distingue explicitement ces réponses.
- L’historique reste en mémoire, sans persistance après redémarrage.
