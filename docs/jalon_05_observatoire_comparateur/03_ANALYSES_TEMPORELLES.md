# 03 — Analyses temporelles

`app/analytics.py` calcule l’écart `final − initial` et le taux `(final − initial) / initial × 100` si la base est non nulle. Le CAGR exige un grain annuel, un nombre d’années positif, des dates alignées et deux valeurs strictement positives. Les valeurs non calculables sont nulles dans l’API.

Une série est isolée par indicateur, catégorie et grain. L’API contrôle l’unité, l’identifiant de source et la version de transformation. Elle signale les lacunes et les observations absentes ou masquées. Une lacune ou une incompatibilité suspend les variations. La CNSS chargée contient uniquement 2022. Le parcours réel affiche cet état sans courbe d’évolution.
