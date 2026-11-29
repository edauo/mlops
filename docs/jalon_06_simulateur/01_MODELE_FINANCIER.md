# 01 — Modèle financier

## Périmètre

Le simulateur est un modèle mensuel déterministe d'un projet mono-produit. Il utilise exclusivement les hypothèses saisies dans le formulaire. Les effectifs CNSS 2022 disponibles dans PostgreSQL sont contextuels et ne déterminent aucun prix, coût ou volume.

## Paramètres

Investissement initial, prix unitaire, volume mensuel, coûts fixes, coût variable unitaire, autres charges mensuelles, fonds de roulement initial, apport, prêt, taux annuel saisi, durée de remboursement et horizon de 1 à 60 mois.

Les scénarios appliquent des multiplicateurs aux volumes, prix, coûts variables et coûts fixes. Les multiplicateurs sont modifiables et bornés entre 0 et 5.

## Résultat et trésorerie

Le résultat opérationnel simplifié est le chiffre d'affaires diminué des coûts variables, fixes et autres charges. Les intérêts réduisent le résultat avant impôt présenté. Le remboursement du principal ne constitue pas une charge de résultat, mais une sortie de trésorerie.

La trésorerie libre M0 correspond à l'apport et au prêt moins l'investissement initial et le fonds de roulement alloué. Chaque mois, les ventes sont encaissées et les charges ainsi que l'échéance de prêt sont payées dans le même mois. Aucun délai de paiement n'est supposé.

## Indicateurs

- Seuil mensuel en unités : coûts fixes mensuels et charges supplémentaires divisés par la marge unitaire, lorsque la marge unitaire est positive.
- Seuil en chiffre d'affaires : seuil en unités multiplié par le prix.
- Récupération : premier mois où le résultat cumulé après intérêts couvre investissement initial et fonds de roulement. Elle est absente si le seuil n'est pas atteint dans l'horizon.
- ROI : (résultat cumulé avant impôt après intérêts − investissement initial − fonds de roulement) / (investissement initial + fonds de roulement) × 100. Il est absent si le capital engagé est nul.

La récupération et le ROI ignorent le financement du projet à l'exception de ses intérêts. La trésorerie, elle, inclut apport, versement du prêt et remboursement du principal.

