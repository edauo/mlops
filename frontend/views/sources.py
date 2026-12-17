"""Page « Sources & méthodologie »."""

import streamlit as st

from frontend.core import FREQUENCIES, LABELS, api, period_label, source
from frontend.design.components import page_header, panel_title


def sources_page(catalog):
    page_header("Comprendre", "Sources & méthodologie",
                "Définitions, couverture et provenance de chaque indicateur de l’Observatoire.")
    for row in catalog:
        with st.container(border=True):
            panel_title(f"{row['label']} · {LABELS[row['dimension']]}")
            st.write(row["definition"])
            st.caption(f"{row['unit']} · {FREQUENCIES[row['grain']]} · {', '.join(period_label(p, row['grain']) for p in row['periods'])}")
            source(row)
            with st.expander("Provenance détaillée"):
                st.json({key: row[key] for key in ("dataset_id", "source_resource_id", "sha256", "transform_version")})
    st.write("Les variations exigent une série cohérente. Le score Min–Max pondéré exige deux indicateurs communs à poids positif. "
             "La sensibilité modifie chaque poids de ±20 % à tour de rôle.")


with st.spinner("Lecture du catalogue…"):
    _catalog = api("indicators")
if _catalog:
    sources_page(_catalog)
else:
    st.info("Aucun indicateur disponible dans le catalogue.")
