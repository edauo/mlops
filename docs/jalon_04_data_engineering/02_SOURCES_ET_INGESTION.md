# 02 — Sources et ingestion

La ressource opérationnelle est **DATA-01**, publiée par la CNSS sur data.gov.ma, licence affichée ODbL. Identifiant de ressource `d00ae7d1-67d3-4e90-99ab-2db35c58f810`. L'inventaire J2 fournit la fiche et l'URL de téléchargement. [Fiche de la ressource](https://www.data.gov.ma/data/fr/dataset/entreprises-declarantes-aupres-de-la-cnss-en-2022/resource/d00ae7d1-67d3-4e90-99ab-2db35c58f810)

Le téléchargement HTTPS a livré **12 448 octets**, avec SHA-256 `96978c6d701c48efdf058c94d3e06fce59fc03fb422a5645036f187a55bee596`. Le code autorise les deux hôtes exacts data.gov.ma et www.data.gov.ma, contrôle les redirections et conserve les octets, l'horodatage, l'URL, la taille, les validateurs HTTP et la licence. La récupération suivante transmet ETag et Last-Modified disponibles. Même contenu signifie même chemin brut. Le rejeu hors ligne vérifie l'empreinte d'une copie officielle déjà obtenue.

DATA-02 et l'IPC restent hors du périmètre de ce chargement. Le pipeline ne lit aucune transcription pour produire les observations. La première conséquence d'un échec de lecture ou de validation est un rapport FAIL associé au lot.
