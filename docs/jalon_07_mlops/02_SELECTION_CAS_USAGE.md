# 02 — Sélection du cas d'usage

| Option | Besoin de données | État actuel | Décision |
|---|---|---|---|
| Prévision économique | Plusieurs périodes comparables par cible et historique suffisant pour un test chronologique | Une seule année par série | Bloquée |
| Classification | Cible réelle et étiquettes | Aucune étiquette dans le schéma chargé | Non applicable |
| Clustering | Plusieurs caractéristiques mesurées par entité et nombre d'entités défendable | Un indicateur, 12 régions ou 10 secteurs, ventilations non croisées | Non justifié |
| Détection d'anomalies | Référentiel de comparaison, variables explicatives et validation métier | Agrégats de population sans variables explicatives | Non justifiée |

**Cas principal retenu : gate de faisabilité et de qualité des données avant entraînement.** C'est un workflow MLOps réel, pas un modèle. Il prouve l'extraction, la validation de provenance, le rapportage, le versionnement et l'enregistrement de l'expérience. L'état produit reste expérimental sans prédiction.

Le prochain candidat à réévaluer est la prévision d'un indicateur publié sur plusieurs périodes comparables par data.gov.ma. Si ces séries ne sont pas disponibles, envisager un clustering exploratoire seulement après audit d'un tableau multivarié effectivement croisé.

