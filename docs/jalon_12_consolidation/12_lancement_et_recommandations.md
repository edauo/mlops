# 12.12 — Lancement et suite

## Lancement local

Le worktree se trouve à `C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-integration`. Il possède une `.venv` créée mais incomplète, car PyPI était injoignable. L’environnement de dépendances vérifié se trouve dans `..\new-chat\.venv`.

Depuis PowerShell, après démarrage/configuration PostgreSQL :

```powershell
Set-Location 'C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-integration'
..\new-chat\.venv\Scripts\python.exe -m app.migrate
..\new-chat\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8003
```

Dans une autre fenêtre, lancer l’interface :

```powershell
Set-Location 'C:\Users\mouad\Documents\ChatGPT\Projet mlops\work-integration'
..\new-chat\.venv\Scripts\python.exe -m streamlit run frontend/home.py --server.address 127.0.0.1 --server.port 8503
```

Ces commandes sont une procédure, pas une preuve de démarrage; PostgreSQL et l’API étaient indisponibles pendant ce jalon.

## Limites et recommandations ML

- Terminer l’adaptateur Gold après installation de `xlrd`, rejouer les parseurs et tests, puis publier uniquement les lignes dont le hash, le grain, l’unité, la période, l’additivité et les dimensions sont contrôlés.
- Garder les 2 290 lignes `REVIEW`, les périodes académiques/campagnes et les séries sans candidat en quarantaine jusqu’à une résolution métier. Ne pas traiter le volume estimé de 825 521 comme cible.
- Utiliser les séries temporelles validées comme covariables retardées, avec séparation temporelle train/validation/test. Séparer les taux, stocks, indices et flux; conserver bases statistiques et fréquences natives.
- Refaire les tests complets dans un environnement verrouillé, charger la base isolée, tester les endpoints HTTP, puis exécuter T01–T08 avec Qwen réel et enregistrer prompts, réponses, latences et preuves.
- Installer DVC depuis le lock, contrôler les empreintes et enregistrer les références uniquement après validation du build final.
