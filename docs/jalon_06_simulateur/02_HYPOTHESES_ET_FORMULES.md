# 02 — Hypothèses et formules

Toutes les valeurs financières sont exprimées en MAD. Les calculs monétaires sont arrondis au centime. Les volumes peuvent être fractionnaires pour autoriser des multiplicateurs de scénario.

| Indicateur | Formule |
|---|---|
| Chiffre d'affaires mensuel | Prix unitaire × volume mensuel |
| Coûts variables | Coût variable unitaire × volume |
| Marge sur coûts variables | Chiffre d'affaires − coûts variables |
| Résultat opérationnel simplifié | Marge sur coûts variables − coûts fixes − autres charges mensuelles |
| Seuil en unités | (Coûts fixes + autres charges) / (prix − coût variable unitaire), si marge unitaire > 0 |
| Seuil en MAD | Seuil en unités × prix |
| Résultat avant impôt | Résultat opérationnel cumulé − intérêts cumulés |
| Trésorerie initiale libre | Apport + prêt − investissement initial − fonds de roulement |
| Flux net mensuel | Encaissements des ventes − charges décaissées − échéance de prêt |
| ROI | (résultat avant impôt cumulé − investissement − fonds de roulement) / capital engagé × 100 |

Le prêt est remboursé par annuités constantes. Pour un taux mensuel `r`, un principal `P` et `n` mois, échéance = `P × r / (1 − (1+r)^−n)`. Si le taux est nul, l'échéance est `P/n`. Les intérêts du mois sont calculés sur le solde restant avant remboursement.

Le modèle ne calcule ni impôt, ni TVA, ni amortissement, ni valeur résiduelle, ni inflation, ni besoin de financement par découvert. Ces éléments exigent des règles comptables, fiscales ou des hypothèses supplémentaires et ne sont pas présentés comme des taux officiels.

