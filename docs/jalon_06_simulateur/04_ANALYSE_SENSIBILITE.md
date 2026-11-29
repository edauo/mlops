# 04 — Analyse de sensibilité

Le scénario central est recalculé en faisant varier séparément neuf paramètres de ±10 % : volume, prix, coût variable unitaire, coûts fixes, autres charges, investissement, fonds de roulement, principal emprunté et taux annuel. Le pourcentage est configurable dans l'API entre 1 et 50 %.

Pour chaque variation, l'API rend l'écart au scénario central sur le résultat avant impôt, la trésorerie finale, le seuil d'équilibre en unités et le ROI. Une métrique non calculable reste `null`.

Le classement d'influence est un indicateur de tri heuristique qui agrège les variations absolues, rapportées à la valeur centrale (plancher de normalisation égal à 1). Ce classement aide à repérer les hypothèses à examiner. Il ne constitue ni une analyse statistique ni une mesure de risque.

