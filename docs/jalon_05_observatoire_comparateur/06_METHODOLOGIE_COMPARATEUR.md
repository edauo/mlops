# 06 — Méthodologie du comparateur

La requête délimite une seule ventilation, un grain, une période et au moins deux catégories distinctes. Chaque critère doit couvrir toutes les catégories au sein d’une même source, version et unité. Les unités peuvent différer entre critères, car chacun est normalisé sur sa propre échelle.

Avec deux critères distincts à poids positif et une couverture compatible, l’API produit un classement relatif. Un critère positif manquant rend la comparaison descriptive et suspend tous les scores. Les valeurs brutes disponibles restent visibles. Un poids nul exclut explicitement un critère et n’entraîne pas de redistribution automatique liée à une donnée absente. Avec les données réelles actuelles, un seul critère est disponible. Le mode descriptif fonctionne pour les deux ventilations.
