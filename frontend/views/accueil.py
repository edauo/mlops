"""Page d'accueil : entrer par son profil (« Je suis… ») ou par un secteur."""

import streamlit as st

from frontend.core import safe_api
from frontend.design.components import page_header, panel_title, sector_tile

TILES_PER_ROW = 3


def profile_entry() -> None:
    profiles = (safe_api("journey/profiles") or {}).get("items") or []
    if not profiles:
        return
    with st.container(border=True):
        panel_title("Je suis…")
        st.caption("Un parcours guidé en cinq étapes, avec les chiffres qui comptent pour votre situation.")
        for column, profile in zip(st.columns(len(profiles)), profiles, strict=True):
            if column.button(profile["label"], key=f"home-profile-{profile['id']}", width="stretch"):
                st.session_state["journey-profile"] = profile["id"]
                st.switch_page("views/parcours.py")


def sector_grid() -> None:
    catalogue = safe_api("sectors")
    st.subheader("Explorer par secteur", anchor=False)
    if not catalogue or not catalogue.get("items"):
        st.info("Le catalogue des secteurs est indisponible pour le moment (service de données injoignable).")
        return
    items = catalogue["items"]
    ready = sum(item["status"] == "disponible" for item in items)
    st.caption(f"{ready} secteurs sur {len(items)} disposent de données certifiées. "
               "Les autres sont en préparation : aucun chiffre n'y est affiché.")
    for start in range(0, len(items), TILES_PER_ROW):
        row = items[start:start + TILES_PER_ROW]
        for column, sector in zip(st.columns(TILES_PER_ROW, gap="medium"), row, strict=False):
            with column:
                if sector_tile(sector, key=f"home-sector-{sector['id']}"):
                    st.session_state["sector_id"] = sector["id"]
                    st.switch_page("views/secteur.py")


page_header("Beyond Numbers", "L'économie marocaine, lisible en un coup d'œil",
            "Données officielles certifiées (data.gov.ma), graphiques expliqués et chiffres toujours sourcés.")
profile_entry()
sector_grid()
