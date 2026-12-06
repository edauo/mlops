# 12.5 — Gold Builder V2

Les contrats des sorties Market, Sector, Environment et Construction ont été audités. Ils diffèrent par la représentation des dimensions et des périodes : Market fournit des fichiers `gold_dimensions.json`; Sector fournit des clés Gold et un manifeste de provenance séparé; Environment utilise `indicator_code` et `dimensions_json`; Construction fournit des dimensions natives et un candidat compressé volumineux.

Le Gold central n’a pas été élargi avec ces candidats. Le mandat interdit de considérer le statut `CANDIDATE` comme une certification automatique. Une conversion complète doit encore harmoniser les catégories, fréquences, identités d’indicateur et grains, puis démontrer l’absence de doublons et de pertes. Les tests des parseurs dépendant de `xlrd` n’ont pas pu être rejoués ici; l’Éducation ne possède pas de ligne candidate. Les lignes `REVIEW` ne sont pas promues.

Le build central produit toujours 365 654 faits. Les livraisons sont présentes dans `data/processed/` et prêtes pour l’adaptateur, mais elles ne sont pas encore accessibles depuis le catalogue Gold ni l’Assistant.
