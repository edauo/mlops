# 03 — Préparation des données

`app.mlops.snapshot` exporte depuis PostgreSQL les faits de la dernière version disponible par indicateur, période et cellule, en conservant source, producteur, unité, version, empreinte, localisation et statut qualité.

Le contrôle `app.mlops.assessment` refuse une source dont le schéma ou l'hôte n'est pas `https://data.gov.ma` ou `https://www.data.gov.ma`. Les lignes régionales et sectorielles restent séparées. Aucun encodage, normalisation ou feature engineering n'est appliqué car aucune tâche d'apprentissage n'est retenue.

Il n'y a ni séparation train/validation/test ni split aléatoire. Cette absence est intentionnelle : une seule période ne permet aucun test chronologique honnête. Le snapshot CSV conservé via DVC contient les faits utilisés et leur provenance.

