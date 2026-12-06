# Refonte de l'assistant économique — V2

Date : 6 décembre 2026
Branche de travail : `feature/assistant-v2`
Commit de départ : `62f9023`

## Diagnostic confirmé dans le code

- Les lectures économiques passaient d'abord par PostgreSQL puis par `data/mlops/observations.csv`. Ce fallback n'exposait pas directement le modèle Gold local sous `data/processed/gold/build`.
- La sélection d'indicateur pouvait prendre le premier indicateur de la dimension lorsqu'aucun nom n'était reconnu. Les filtres de période n'étaient pas appliqués à la lecture.
- La lecture d'observations ramenait la dernière période uniquement. Les comparaisons et séries temporelles restaient donc très limitées.
- L'intention était choisie par quelques expressions régulières; une demande de source, une précision elliptique ou un indicateur ambigu n'avait pas de représentation structurée.
- Le RAG mélangeait passages de définition et d'observation. Il ne filtrait pas le type de passage avant le classement.
- L'historique ne conservait pas de contexte métier résolu. Le validateur cherchait des chiffres dans un corpus sérialisé complet, y compris les identifiants et les URL, sans relier un chiffre à sa période ou à son unité.
- Le repli de simulation n'affichait que le scénario central, même si le simulateur calculait trois scénarios.
- La mémoire API est en processus et éphémère; elle n'est pas partagée entre instances.

## Architecture V2

1. `query_understanding.py` produit un plan structuré : intention, période, agrégation, opération et références. Après consultation des dimensions Gold, le service renseigne l'indicateur et les régions ou secteurs résolus. Les demandes ambiguës sont renvoyées comme demandes de précision.
2. `gold_access.py` lit en lecture seule les tables dimensionnelles et les faits du snapshot local. Le catalogue, les entités et les observations passent par des fonctions paramétrées et aucun SQL n'est généré. Les sources qui ne pointent pas en HTTPS vers `data.gov.ma` sont écartées.
3. `analytics_engine.py` calcule comparaisons, ratios entre deux observations compatibles, variations absolues et relatives, tendances, statistiques descriptives et classements. Il rejette les mélanges d'indicateurs, d'unités ou de périodes incompatibles.
4. `rag.py` accepte désormais un filtre de type de passage. Le service ne demande que définitions, métadonnées et documents; les questions chiffrées utilisent Gold.
5. `conversation_memory.py` résout les suivis par reprise de la requête précédente, et l'API conserve indicateur, période, entités, valeurs, opération et sources dans une mémoire de session limitée au processus.
6. `evidence_validator.py` compare les nombres générés aux champs numériques autorisés des observations, calculs, hypothèses et périodes. Un chiffre non étayé déclenche une réponse déterministe construite à partir des preuves.
7. Le LLM reste un adaptateur d'explication. Son indisponibilité ou son délai maximal de 30 secondes déclenche un repli déterministe. Le fournisseur et le modèle restent ceux de la configuration existante.

## Gold local examiné

Le snapshot exploité est `data/processed/gold/build`. Le chargement réel du fichier `fact_observation.csv` retourne 365 654 lignes, 147 indicateurs, 25 géographies et 32 secteurs. Le rapport `run_report.json` de cette copie décrit une exécution précédente à 352 808 faits; le décompte du CSV utilisé par l'assistant est la mesure retenue pour cette branche. Le rapport de build annonce également 365 654 faits. Aucun accès à PostgreSQL n'est effectué.

Exemple vérifié dans le CSV : `CNSS:entreprises_declarantes`, Casablanca-Settat, 2022 = 102 595 entreprises. La source rattachée à l'observation est une URL HTTPS de `data.gov.ma`, et la ligne conserve le localisateur de la source.

## Intégration centrale

- `app/main.py` de cette branche inclut déjà `assistant_router` sous `/api/assistant`; aucune modification de ce fichier n'est requise.
- Lors de l'intégration, reprendre le contenu de `app/assistant/` et les tests/documentations associés, et rendre `data/processed/gold/build` disponible au même chemin relatif à la racine du dépôt.
- Installer les dépendances du groupe assistant et les dépendances de développement : `python -m pip install -e ".[assistant,dev]"`.
- Configurer le fournisseur via les paramètres existants `MEI_LLM_PROVIDER`, `MEI_LLM_BASE_URL`, `MEI_LLM_MODEL` et, pour un fournisseur compatible, `MEI_LLM_API_KEY`. Ne pas versionner de clé.
- Vérifier `/api/assistant/status` (`gold_snapshot_available`, `llm_available`, `rag_index_available`), puis appeler `/api/assistant/chat` avec un `session_id` stable.
- Les faits sont indexés dans la mémoire du processus au premier accès. Après remplacement du snapshot, redémarrer uniquement l'instance assistant pour recharger l'index; ne pas utiliser cette procédure pour redémarrer les conteneurs communs.
- La mémoire conversationnelle est locale au processus et plafonnée à 100 sessions; une intégration multi-instance nécessitera un stockage de session partagé approuvé séparément.

## Limites

- Le Gold de cette copie ne contient que les faits effectivement publiés dans le modèle présent; une absence dans Gold reste une absence, aucune extrapolation n'est faite.
- Le classement d'indicateurs et l'extraction des entités sont déterministes et conservateurs. Les cas sans correspondance fiable demandent une précision.
- Le RAG dépend de l'index local existant. Aucun document méthodologique indépendant de l'index n'a été ajouté dans cette refonte.
- La qualité linguistique de Qwen et le benchmark Gemini ne sont pas revendiqués comme validés par les tests locaux disponibles.
