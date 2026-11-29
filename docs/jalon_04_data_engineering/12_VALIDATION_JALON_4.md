# 12 — Validation du Jalon 4

**Prêt pour revue.** Les données CNSS 2022 ont été récupérées exclusivement sur data.gov.ma et chargées à partir des octets d'origine. Le brut et son manifeste sont conservés. L'extraction et les règles sont documentées, les contrôles sont traçables, la base contient les faits détaillés, et les deux relectures n'ont créé aucun doublon. Le workflow Prefect et DVC ont été exécutés. Les tests et les services locaux ont été vérifiés.

**Limites qui restent applicables.** Le contrat couvre le classeur CNSS 2022 et reconnaît sa structure. Une rupture de schéma ou de catégories exige une mise à jour contrôlée. Les deux ventilations ne fournissent pas un croisement région × secteur. DVC utilise un remote local et aucune récurrence n'a été activée. La saisie et les visualisations de la démonstration restent indépendantes des faits PostgreSQL. L'IPC et les autres candidats nécessitent leurs propres preuves et extracteurs.

**Décision avant Jalon 5.** Valider l'utilisation du millésime 2022 comme contexte historique et le périmètre des futurs affichages. Le tableau régional peut éclairer le poids relatif des déclarants dans les régions. Le tableau sectoriel peut éclairer leur répartition nationale. Le Jalon 5 attend une validation explicite.
