# Évaluation

## Jeu de cas

Le jeu manuel et automatisé couvre: fait CNSS par région, comparaison de deux régions, simulation avec hypothèses fournies, simulation sans hypothèses, demande de prévision ML, question documentaire, entité absente, question hors périmètre et réponse contenant un chiffre inventé.

Les données synthétiques présentes dans les tests sont des fixtures explicitement artificielles, isolées dans les tests et jamais versées dans le corpus économique.

## Mesures prévues

- Exactitude numérique: égalité avec le résultat d'outil sur les cas chiffrés.
- Provenance: liens correspondant au dataset/version et hôte data.gov.ma.
- Pertinence: intention et outil attendus sur l'ensemble de cas.
- Gestion d'absence: pas de chiffres sur une entité absente ou une prévision non validée.
- Qualité pédagogique: revue humaine de clarté, distinction observation/simulation et limites.
- Latence: temps API total, séparé si possible entre outil et génération.

## Résultats obtenus à cette étape

Les tests unitaires/API déterministes vérifient le routage, la provenance, les calculs existants, le contrôle d'un chiffre non étayé et le contrat d'API avec doubles de test. La latence et la qualité du LLM ne sont pas mesurées tant qu'une conversation réelle n'a pas été exécutée et chronométrée. Ne pas présenter le test unitaire comme une validation de qualité linguistique.
