# 01 — Vision produit

## Problème et proposition de valeur

Au moment d'ouvrir une activité ou de réviser un projet, l'utilisateur doit répondre à deux questions différentes. Quel contexte économique est observable dans les données publiques ? À partir de quel niveau de ventes, de marge ou de trésorerie son projet devient-il fragile ? Des statistiques trop agrégées et un prévisionnel sans hypothèses visibles rendent ces deux lectures difficiles à rapprocher.

**Vision proposée.** Depuis un même parcours, l'utilisateur consulte un indicateur public daté, vérifie sa définition, puis teste en MAD des hypothèses de prix, de volume et de coûts. Il peut expliquer sa décision en citant le contexte observé, les hypothèses retenues et les facteurs qui font varier les résultats.

| Question | Valeur apportée | Limite de décision |
|---|---|---|
| Que sait-on sur l'activité et le territoire ? | Indicateur, définition, millésime, périmètre et source accessibles. | Le niveau observé fixe la finesse de l'analyse. |
| Quel volume couvre les charges ? | Seuil calculé sur une marge unitaire et des charges explicites. | La réponse dépend des hypothèses saisies. |
| Que se passe-t-il si les coûts augmentent ? | Écarts entre scénarios et mois où le solde devient négatif. | Le résultat dépend du modèle de flux et des délais retenus. |

## Périmètre et priorités

Le **MVP proposé** couvre une activité mono-offre, en MAD, sur un horizon fixe de 12 mois à partir du démarrage. L'utilisateur renseigne ses propres chiffres et compare un scénario de référence à un scénario modifié. Un observatoire contextualise la décision sur au moins un indicateur admissible, avec au moins deux valeurs comparables sur une dimension effectivement couverte. Le couplage observatoire–simulateur est éditorial : le contexte est affiché avec ses limites et aucune valeur publique n'est automatiquement convertie en prix, demande, loyer ou coût.

Les nouveaux entrepreneurs constituent la cible primaire proposée. Les dirigeants de petites entreprises constituent la cible secondaire, en réutilisant le simulateur pour des décisions simples de coûts et de prix. Les analyses d'expansion, le classement multicritère, les prévisions ML et l'assistant IA sont des capacités conditionnelles ou reportées selon le [backlog](08_BACKLOG_MVP.md).

Le premier mode de déploiement proposé est un pilote académique à accès restreint, sans persistance des saisies métier. Toute décision sur une diffusion commerciale dépend de l'examen des licences, des contrôles de sécurité et d'un retour d'usage. Les contraintes pédagogiques sont à confirmer avant de figer la livraison.

## Architecture conceptuelle

| Bloc | Responsabilité | Interface conceptuelle |
|---|---|---|
| Catalogue et préparation | Capturer, qualifier et versionner les seules sources autorisées. | Table d'indicateurs et manifeste de publication. |
| Observatoire | Exposer une lecture descriptive par dimensions disponibles. | Indicateur versionné, définition, filtres et provenance. |
| Simulateur | Appliquer des règles déterministes à des hypothèses saisies. | Scénario, version des règles, résultats mensuels. |
| Comparateur, ML et assistant | Exploiter les contrats précédents quand leurs prérequis sont remplis. | Entrées autorisées, preuves et résultats typés. |

Le socle académique proposé repose sur la reproductibilité de la chaîne de données, le versionnement, les contrôles et un suivi d'exécution. Un résultat ML ou IA est présenté comme distinct selon son statut et ses preuves. Voir les [arbitrages](10_QUESTIONS_OUVERTES.md) sur les obligations pédagogiques.
