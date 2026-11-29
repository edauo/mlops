# Génération des réponses

Le prompt système demande une rédaction naturelle, claire et pédagogique, sans format obligatoire. Il interdit l'invention de chiffres, faits, calculs, sources et SQL; il demande de distinguer observation, calcul, hypothèse et interprétation et de signaler toute insuffisance de données.

L'entrée de génération est un JSON borné comprenant la question, quelques tours récents, le résultat exact de l'outil et les références. L'appel au LLM ne reçoit ni accès PostgreSQL, ni secret, ni fonction d'exécution de code. Les calculs issus de app.finance restent la référence.

Réponse de repli déterministe: disponible si Ollama est inaccessible. Pour les demandes financières sans hypothèses, elle les réclame. Pour le volet ML, elle annonce explicitement qu'aucun modèle n'a été validé. Pour une observation, elle restitue la valeur et son unité uniquement si l'outil l'a trouvée.

Les liens officiels sont affichés séparément par Streamlit à partir du contrat API, même si le modèle oublie de citer le passage dans sa prose.
