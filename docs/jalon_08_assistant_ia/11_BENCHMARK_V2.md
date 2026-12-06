# Diagnostic et benchmark de l'assistant V2

Date d'exécution : 6 décembre 2026
Branche : `feature/assistant-v2`
Commit de départ : `62f9023`

## Référence avant refonte

Les mesures ci-dessous proviennent du brief de la mission; les journaux/prompt exacts du benchmark initial T01–T08 n'étaient pas présents dans la branche examinée.

| Fournisseur | Disponibilité donnée | Replis donnés | Constat |
|---|---:|---:|---|
| Qwen 2.5 3B | 8/8 réponses HTTP | 7 | La disponibilité HTTP ne garantissait pas une réponse fonctionnelle sans repli. |
| Gemini 3.8 Flash | 7/8 réponses HTTP | 6/7 réponses reçues | Une indisponibilité fournisseur s'ajoutait aux erreurs fonctionnelles. |

Les défauts structurels observés dans le code incluaient la sélection implicite d'un indicateur, le recours à PostgreSQL avant la copie locale Gold, la récupération au dernier millésime uniquement, le mélange de données chiffrées et de définitions dans le RAG, une mémoire limitée aux tours bruts, une validation numérique globale et une réponse de simulation centrée sur un seul scénario.

## Données réelles vérifiées après refonte

Les mesures suivantes ont été exécutées directement sur la copie locale Gold, sans PostgreSQL et sans données synthétiques :

| Vérification | Résultat observé |
|---|---|
| Faits dans `fact_observation.csv` | 365 654 |
| Indicateurs / géographies / secteurs | 147 / 25 / 32 |
| Entreprises déclarantes CNSS, Casablanca-Settat, 2022 | 102 595 entreprises |
| Même indicateur, 2021 | 97 500 entreprises |
| Variation calculée 2021→2022 | +5 095, soit +5,2256 % |
| Provenance de l'observation 2022 | URL HTTPS `data.gov.ma`, avec localisateur de source |

Le calcul de tendance respecte ici le même indicateur, l'unité « entreprises » et les périodes de la série. La valeur 2021–2022 est une variation descriptive historique, pas une prévision.

## Régression T01–T08

Les tests `tests/test_assistant_benchmark.py` reprennent les huit classes d'échec du brief. Ils constituent un jeu reproductible local, mais pas une comparaison exacte des prompts T01–T08 initiaux, absents de ce checkout.

| Cas | Scénario | Résultat attendu dans le test |
|---|---|---|
| T01 | Recherche Gold avec période et source | Observation 2022 exacte, outil Gold et lien officiel |
| T02 | Question de tendance sur deux années | Série filtrée et variation calculée |
| T03 | Comparaison de deux régions | Même indicateur et période, deux valeurs comparables |
| T04 | Simulation financière | Trois scénarios, trésorerie, seuil et ROI présents |
| T05 | Suivi « quelles sont tes sources ? » | Reprise de la question précédente et source Gold |
| T06 | Question sous-spécifiée | Clarification au lieu d'un indicateur choisi arbitrairement |
| T07 | Période future | Donnée absente, sans extrapolation |
| T08 | Chiffre inventé par le LLM | Repli numérique fondé sur Gold |

Les appels LLM sont simulés par des réponses contrôlées dans les tests fonctionnels; les tests ne mesurent donc ni la qualité linguistique du modèle ni sa disponibilité.

## Exécution et limites de vérification

- La compilation syntaxique des 16 modules et fichiers de tests assistant a réussi.
- `git diff --check` n'a signalé aucune erreur de whitespace; Git a seulement averti que certains fichiers LF pourront être convertis en CRLF.
- Un smoke test indépendant des dépendances applicatives a chargé les 365 654 faits locaux, récupéré les valeurs 2021/2022, calculé la variation et vérifié le rejet d'un chiffre non prouvé.
- La suite pytest n'a pas pu s'exécuter dans l'environnement disponible : `pytest`, `pydantic-settings`, `asyncpg`, `streamlit`, `scikit-learn` et `joblib` sont absents.
- Ollama n'était pas joignable sur `127.0.0.1:11434`; aucun appel réel à Qwen n'a été effectué. Aucun appel Gemini n'a été lancé. Les résultats de disponibilité fournisseur après refonte sont donc **non mesurés**.

## Relancer dans l'environnement projet

Depuis la racine `work-assistant` et son environnement Python 3.14 :

```powershell
python -m pip install -e ".[assistant,dev]"
python -m pytest tests/test_assistant.py tests/test_assistant_benchmark.py -q
```

Pour un benchmark réel Qwen, démarrer le service Ollama local et confirmer que le modèle configuré est disponible. Les métriques à enregistrer séparément sont : disponibilité du fournisseur, latence fournisseur, intention/outils attendus, exactitude des chiffres, provenance, clarification, repli et respect de la mémoire. Un résultat sans appel réel au modèle ne doit pas être présenté comme une mesure de génération.
