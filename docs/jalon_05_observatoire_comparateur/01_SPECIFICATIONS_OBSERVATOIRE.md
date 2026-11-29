# 01 — Spécifications de l’observatoire

**État initial.** Le cadrage J1 place l’observatoire traçable parmi les fonctions indispensables. L’audit J2 a retenu la source régionale comme historique conditionnel. L’architecture J3 apporte FastAPI, PostgreSQL et Streamlit. J4 a qualifié le fichier brut et inséré 22 faits. Au démarrage du J5, l’API exposait `/health` et la démonstration affichait un relevé CSV. Les services locaux devaient être relancés.

L’écran de production enchaîne indicateur, ventilation, fréquence, période et catégories. Il utilise le même jeu filtré pour les barres et le tableau. La lecture des valeurs manquantes conserve leur statut. La source, le millésime, l’unité et les limites accompagnent les résultats. Une courbe est réservée à une série compatible et complète. Aucun fond cartographique n’a été qualifié.
