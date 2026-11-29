# 03 — Extraction et transformation

Le XLSX doit contenir un onglet, les deux intitulés attendus et les en-têtes 2022. L'extracteur lit A:C et repère les blocs par marqueurs. Les titres fusionnés peuvent être lus dans leur cellule d'ancrage. Le format ZIP/XLSX et des limites de taille sont contrôlés. L'extraction lit les valeurs enregistrées des cellules sans réécrire le classeur.

| Étape | Résultat |
|---|---|
| STAGING | 24 lignes utiles, dont 22 observations détaillées et 2 totaux de contrôle. Libellé, effectif, part et coordonnée Excel sont conservés. |
| Standardisation | Espaces, accents et ponctuation servent à la correspondance des libellés. Le libellé d'origine est conservé et la clé cible est locale à la CNSS. |
| VALIDATED | 22 observations avec unité, période, dimension, code, état de cellule et provenance. Les deux totaux restent des contrôles. |

Les extractions génériques CSV et JSON restent utiles si une future ressource qualifiée les requiert. Ici, CSV et JSON servent de formats de sortie. Le lot n'impute ni valeur ni observation et ne croise pas les ventilations.
