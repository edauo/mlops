"""Point d'entrée Streamlit de Beyond Numbers : thème, barre latérale et navigation.

Chaque page vit dans son propre fichier sous ``frontend/views``. La page de suivi
technique des modèles reste routée mais n'apparaît pas dans la navigation.
"""

import streamlit as st

from frontend.core import render_sidebar_status
from frontend.design.components import apply_theme, brand

# ?page=… des anciennes URL (navigation par boutons radio) → fichier de la page.
LEGACY_PAGES = {
    "Vue d’ensemble": "accueil", "Accueil": "accueil", "Observatoire": "observatoire",
    "Comparateur": "comparateur", "Mon parcours": "parcours", "Chômage & prévision": "chomage",
    "Chômage et emploi": "chomage", "Simulateur financier": "simulateur", "Assistant IA": "assistant",
    "Sources & méthodologie": "sources", "Sources et méthodologie": "sources",
    "interne-modeles": "interne_modeles",
}


def build_pages() -> dict:
    return {
        "Découvrir": [
            st.Page("views/accueil.py", title="Accueil", icon=":material/home:", default=True),
            st.Page("views/parcours.py", title="Mon parcours", icon=":material/route:"),
        ],
        "Explorer": [
            st.Page("views/chomage.py", title="Emploi & chômage", icon=":material/work:"),
            st.Page("views/observatoire.py", title="Observatoire", icon=":material/monitoring:"),
            st.Page("views/comparateur.py", title="Comparateur", icon=":material/compare_arrows:"),
        ],
        "Simuler": [
            st.Page("views/simulateur.py", title="Simulateur financier", icon=":material/calculate:"),
        ],
        "Comprendre": [
            st.Page("views/assistant.py", title="Assistant", icon=":material/forum:"),
            st.Page("views/sources.py", title="Sources & méthodologie", icon=":material/menu_book:"),
        ],
        # Route interne : atteinte par URL (/interne_modeles), absente de la navigation.
        "Interne": [
            st.Page("views/interne_modeles.py", title="Suivi technique des modèles", visibility="hidden"),
        ],
    }


def main():
    st.set_page_config(page_title="Beyond Numbers", layout="wide")
    apply_theme()
    brand(st.sidebar)
    navigation = st.navigation(build_pages())
    legacy = LEGACY_PAGES.get(st.query_params.get("page", ""))
    if legacy:
        st.query_params.pop("page", None)
        st.switch_page(f"views/{legacy}.py")
    render_sidebar_status()
    navigation.run()


main()
