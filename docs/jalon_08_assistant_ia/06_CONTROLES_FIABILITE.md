# Contrôles de fiabilité

1. **Provenance du RAG**: construction limitée aux URL HTTPS des hôtes data.gov.ma; source, version, période et localisateur sont propagés.
2. **Calculs**: exécutés par les services métier Python existants. Les hypothèses financières sont typées/validées par Pydantic.
3. **Chiffres générés**: vérification lexicale des tokens numériques contre le contexte des outils et sources. En cas de chiffre non étayé, la réponse est remplacée par une formulation de repli déterministe.
4. **Données absentes**: pas de valeur substituée; l'assistant formule une limite ou demande une précision.
5. **Comparabilité**: la comparaison utilise le même indicateur, millésime et dimension. Aucune addition ou jointure des marges régionales et sectorielles n'est faite.
6. **Prévisions**: l'assistant relaie le statut ML réel; l'état actuel ne permet aucune prédiction validée.
7. **Sources UI**: les liens affichés proviennent du contrat de réponse et sont distincts du texte libre du LLM.

Le contrôle de chiffres est une barrière pragmatique, pas une preuve formelle: il peut rejeter un bon formatage inhabituel ou laisser passer une valeur numérique présente ailleurs dans le contexte. L'évaluation doit suivre les cas de faux positifs. Il ne remplace pas les revues du domaine.

La simulation n'intègre pas fiscalité, TVA, amortissement, saisonnalité, décalages de paiement ou conseil d'investissement; voir les limites du Jalon 6.
