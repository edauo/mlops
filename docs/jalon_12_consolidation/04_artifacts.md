# 12.4 — Artefacts et couverture

Les sorties existantes des worktrees ont été copiées sans modification. Comparaison exhaustive des chemins et SHA-256 : Market 20/20 fichiers identiques; Sector 28/28; Construction 6/6; Environment 24/24. Le parseur Market a aussi été relancé : il a contrôlé les 43 hashes Raw attendus et produit les mêmes 20 artefacts que la livraison.

| Domaine | Lignes Silver locales | Lignes candidates `CANDIDATE` | Lignes `REVIEW` |
|---|---:|---:|---:|
| Entrepreneuriat | 5 172 | 2 844 | 0 |
| Immobilier | 68 148 | 0 | 0 |
| Consommation | 1 542 | 1 542 | 0 |
| Agriculture | 2 364 | 906 | 1 458 |
| Commerce extérieur | 2 480 | 1 954 | 526 |
| Industrie | 385 | 163 | 222 |
| Tourisme | 625 | 541 | 84 |
| Assurances | 278 | 253 | 0 |
| Démographie | 13 | 13 | 0 |
| Éducation | 160 | 0 | 0 |
| Énergie | 566 | 566 | 0 |
| Numérique | 1 521 | 1 413 | 0 |
| Transport et logistique | 55 | 54 | 0 |
| Construction | 471 509 | 457 568 | 0 |
| **Total** | **554 818** | **467 817** | **2 290** |

L’immobilier et l’Éducation n’ont produit aucun candidat Gold dans les livraisons actuelles. Les périodes de campagne et les périodes académiques ne sont pas converties en années calendaires.

Contrôle complémentaire sur les 467 817 candidats : 88 ressources uniques ont été rapprochées au manifeste Raw. URL officielle, `source_key`, SHA déclaré et SHA du fichier local ont été contrôlés; zéro erreur. Ce contrôle de provenance ne certifie pas à lui seul la sémantique du grain ou l’additivité.
