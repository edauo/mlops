# 04 — Expériences et modèles

Aucune baseline de prévision ni aucun estimateur supervisé ou non supervisé n'a été ajusté. Sans observations temporelles indépendantes, comparer une baseline à Ridge, Random Forest ou Gradient Boosting produirait un score non interprétable ou une fuite entre catégories.

Le workflow exécute un gate déterministe sur les données et consigne cette expérience comme `NO_GO_MODEL_TRAINING`. MLflow conserve les paramètres de provenance, les métriques de profilage et le rapport. Aucun artefact modèle n'est enregistré ni promu.

