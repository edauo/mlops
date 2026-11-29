# 01 — Faisabilité ML

## Sources examinées

L'audit J2 identifie notamment les tableaux CNSS 2021/2022 et des ressources IPC mensuelles annoncées au catalogue. Les cellules des ressources IPC et leurs colonnes n'ont pas été vérifiées dans cet audit. La base opérationnelle J4/J5 ne charge que le classeur CNSS 2022 publié sur data.gov.ma.

## Profil réellement interrogé dans PostgreSQL

| Mesure | Résultat |
|---|---:|
| Lignes dans `fact_economic_indicator` | 22 |
| Indicateurs | 1 (`cnss_declarants`) |
| Périodes | 1 (2022-01-01) |
| Ventilation régionale | 12 catégories |
| Ventilation sectorielle | 10 catégories |
| Lignes non utilisables | 0 |
| Unités | 1 |
| Versions publiées | 1 |

Les 12 régions et 10 secteurs sont deux marges distinctes. Elles ne forment pas 22 exemples d'une même population ni une table région × secteur.

## Conclusion

Pas de cible labellisée pour une classification. Une seule période par série empêche un découpage chronologique entraînement/validation/test. Une variable agrégée et 12 catégories au maximum par marge ne justifient pas un clustering ou une détection d'anomalies de production. Aucun entraînement, score prédictif ou modèle n'est déclaré.

