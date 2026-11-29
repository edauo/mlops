# Routage et conversation

Le routeur déterministe classe chaque demande dans une catégorie: simulation financière, statut ML, comparaison, documentaire, observation ou hors périmètre. Les catégories à calcul métier prennent priorité sur les intentions générales.

Le routage repose actuellement sur des expressions lexicales françaises et des noms présents au catalogue. Il constitue un premier MVP, pas un classifieur général de langage. Une ambiguïté ou une entité non reconnue doit conduire à demander une précision ou à exposer les choix disponibles.

Le client peut fournir au plus 12 tours récents; le contexte de génération est limité aux 8 derniers. Le serveur conserve au maximum 100 historiques, en mémoire de processus. Les outils reconsultent PostgreSQL à chaque demande factuelle; une réponse précédente n'est pas utilisée comme nouvelle source de vérité. La persistance multi-utilisateur et multi-instance est hors périmètre.

Les références conversationnelles vagues (« et là-bas ? ») ne sont pas garanties. Pour le MVP, le suivi est fiable quand la question reprend un nom d'entité ou le sujet explicitement.
