# 12.6 — Validation Gold

Build hors ligne exécuté dans le worktree isolé avec `python -m app.data_pipeline.gold` et les Raw/manifeste copiés localement.

| Contrôle de la référence publiée | Résultat |
|---|---:|
| Faits | 365 654 |
| Indicateurs | 147 |
| Séries géographiques | 25 |
| Secteurs | 32 |
| Lignes Gold sans unité | 0 |
| Doublons de grain | 0 |
| Sources orphelines | 0 |
| Lignes `REVIEW` publiées | 0 |
| Faits conservés par rapport au snapshot initial | Oui |
| SHA-256 de `fact_observation.csv` | `396b2ea8a401e774811e8ac0c2bd82adc732edf083cca3b402f3977afae68f0a` |

Le SHA-256 du fichier de faits après reconstruction est identique à celui du snapshot de la baseline. La construction est reproductible pour les domaines déjà certifiés.

La validation des 467 817 nouveaux candidats s’est limitée aux hashes Raw, URLs data.gov.ma, identités de source et compteurs de statut. La validation des grains, clés de dimension, conflits et unités après mapping n’a pas été exécutée puisqu’aucun candidat n’a été ajouté au Gold.
