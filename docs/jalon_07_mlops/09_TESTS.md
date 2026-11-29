# 09 — Tests

Les tests couvrent le profil réel attendu de 22 lignes, le blocage de la prévision et de la classification, la séparation des ventilations, le refus d'une URL externe hors data.gov.ma, le gate qualité en présence d'une valeur manquante et l'endpoint d'état sans modèle.

Les fixtures synthétiques sont confinées aux tests et portent uniquement sur la logique. Elles ne sont ni injectées en base ni utilisées comme données économiques ou expérience modèle.

Résultat de la suite complète avec PostgreSQL de recette activé : **34 tests réussis**, avec un avertissement de dépréciation Starlette TestClient/httpx.

Le protocole exécuté comprend export, DVC add, DVC repro via Prefect, enregistrement MLflow, DVC push et vérification du remote. Une seconde exécution forcée a produit un rapport au SHA-256 identique : `37F9D946CDE89BA8ECC07EEEDCF0AA694E9E41D1C18AF117B669491571368F93`.

