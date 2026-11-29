# 05 — Règles de qualité

| Contrôle | Seuil ou preuve | Niveau si anomalie |
|---|---|---|
| Source, XLSX et structure | Hôte autorisé, conteneur lisible, deux blocs avec en-têtes 2022 | FAIL |
| Grain, clés et catégories | Ensemble exact des 12 régions et 10 catégories, sans doublon dans un bloc | FAIL |
| Effectifs et rapprochement | Entiers non négatifs, somme égale au total si complet, totaux égaux entre blocs | FAIL |
| Valeur absente | Cellule vide conservée avec état `missing`. La somme partielle ne peut dépasser le total. | WARNING |
| Parts | Écart à effectif / total inférieur à 0,000001 pour les observations présentes | WARNING |
| Chargement | Contraintes de grain et FK, contenu du lot relu à l'identique | FAIL |

PASS accepte les contrôles. WARNING charge avec réserve documentée. FAIL bloque le chargement analytique de la version, conserve la provenance disponible et rend le rapport consultable. La comparaison 2021–2022 exige une vérification dédiée de méthode et de catégories.
