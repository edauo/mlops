"""Page d'accueil."""

import altair as alt
import pandas as pd
import streamlit as st

from frontend.core import format_number, projection_margin, safe_api
from frontend.design import tokens as t
from frontend.design.components import kpi_card, page_header, panel_title


def overview_page():
    page_header("Explorer", "Vue d’ensemble",
                "Plateforme d’intelligence économique sur le Maroc : données officielles data.gov.ma, prévision du chômage et assistant documentaire.")
    with st.spinner("Lecture du catalogue…"):
        catalog = safe_api("indicators") or []
    domains = pd.DataFrame((safe_api("gold/domains") or {}).get("items") or [])
    benchmark = safe_api("ml/chomage/benchmark")
    results = (benchmark or {}).get("results") or []

    k1, k2, k3, k4 = st.columns(4)
    kpi_card(k1, "Observations Gold", format_number(domains["observations"].sum()) if "observations" in domains else "—",
             "Couche Gold · data.gov.ma")
    kpi_card(k2, "Domaines Gold", len(domains) if not domains.empty else "—", "Domaines publiés en Gold")
    kpi_card(k3, "Indicateurs Observatoire", len({row["code"] for row in catalog}) if catalog else "—",
             "Ventilés par région ou secteur")
    margin = projection_margin(results)
    kpi_card(k4, "Projection du chômage",
             f"± {format_number(round(margin, 2))} pt" if margin is not None else "—",
             "Marge d’erreur habituelle" if margin is not None else "Projection indisponible")

    shortcuts = [
        ("views/chomage.py", "Chômage & prévision", "Taux HCP et projection du trimestre suivant, avec sa marge d’erreur."),
        ("views/observatoire.py", "Observatoire", "Indicateurs par région et par secteur, avec leurs sources."),
        ("views/assistant.py", "Assistant IA", "Questions en langage naturel, réponses sourcées."),
    ]
    for column, (path, target, text) in zip(st.columns(3, gap="medium"), shortcuts, strict=True):
        with column:
            with st.container(border=True):
                panel_title(target)
                st.caption(text)
                st.page_link(path, label="Ouvrir")

    if not domains.empty and {"domain", "observations"} <= set(domains.columns):
        with st.container(border=True):
            panel_title("Couverture des données Gold par domaine")
            chart = alt.Chart(domains).mark_bar(color=t.ACCENT, cornerRadiusEnd=3).encode(
                x=alt.X("observations:Q", title="Observations", axis=alt.Axis(format="~s", tickCount=6)),
                y=alt.Y("domain:N", sort="-x", title=None),
                tooltip=list(domains.columns),
            ).properties(height=max(200, 26 * len(domains)))
            st.altair_chart(chart, width="stretch")
            with st.expander("Tableau des domaines"):
                st.dataframe(domains, hide_index=True, width="stretch")
    st.caption("Données historiques issues des ressources publiées sur data.gov.ma.")


overview_page()
