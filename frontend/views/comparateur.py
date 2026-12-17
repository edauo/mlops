"""Page « Comparateur » : classement pondéré de régions ou de secteurs d'activité."""

import pandas as pd
import streamlit as st

from frontend.core import LABELS, api, entities, format_number, period_label, select_slice, source
from frontend.design.components import page_header


def comparator(catalog):
    page_header("Explorer", "Comparateur économique",
                "Classement Min–Max pondéré de régions ou de secteurs, avec test de sensibilité aux poids.")
    dimension, grain, rows = select_slice(catalog)
    periods = sorted({p for row in rows for p in row["periods"]}, reverse=True)
    period = st.selectbox("Période commune", periods, format_func=lambda p: period_label(p, grain))
    names = {row["code"]: row["label"] for row in rows if period in row["periods"]}
    labels = entities(dimension)
    available = set()
    for code in names:
        observations = api("observations", {"indicator": code, "dimension": dimension, "period": period,
                                           "grain": grain, "limit": 500})["items"]
        available.update(row["entity"] for row in observations)
    options = [code for code in labels if code in available]
    selected = st.multiselect(LABELS[dimension] + " à comparer", options, default=options[:2],
                              format_func=labels.get, max_selections=30)
    chosen = st.multiselect("Critères", list(names), default=list(names)[:2], format_func=names.get,
                            max_selections=10)
    if len(names) == 1:
        st.info("Un seul indicateur est disponible pour cette période. La comparaison descriptive est disponible.")
    if len(selected) < 2 or not chosen:
        st.caption("Choisissez au moins deux catégories et un indicateur.")
        return
    criteria = []
    for code in chosen:
        weight, direction = 1, "max"
        if len(chosen) >= 2:
            left, right = st.columns(2)
            weight = left.number_input(f"Poids · {names[code]}", min_value=0, max_value=100, value=50, key=f"weight-{code}")
            direction = right.selectbox(f"Sens · {names[code]}", ["max", "min"], key=f"direction-{code}",
                                        format_func=lambda item: "Maximiser" if item == "max" else "Minimiser")
        criteria.append({"indicator": code, "weight": weight, "direction": direction})
    if not any(item["weight"] for item in criteria):
        st.warning("Au moins un poids doit être strictement positif.")
        return
    with st.spinner("Comparaison en cours…"):
        result = api("comparisons/sensitivity", body={"dimension": dimension, "period": period,
                     "grain": grain, "entities": selected, "criteria": criteria})
    base = result["base"]
    table = []
    sources = {}
    for detail in base["details"]:
        row = detail["observation"] or {}
        if row:
            sources[row["dataset_version_id"]] = row
        table.append({"Catégorie": labels[detail["entity"]], "Critère": names[detail["indicator"]],
                      "Valeur": format_number(row["value"]) if row.get("value") is not None else "Indisponible",
                      "Unité": row.get("unit"), "Période": period_label(period, grain),
                      "Version": row.get("dataset_version_id"), "Cellule": row.get("source_locator"),
                      **({"Normalisé /100": detail["normalized"], "Poids saisi": detail["weight_input"],
                         "Poids normalisé (%)": 100 * detail["weight"],
                         "Contribution": detail["contribution"], "Constant": detail["constant"],
                         "Sens": detail["direction"]} if base["status"] == "scored" else {})})
    st.dataframe(pd.DataFrame(table), hide_index=True)
    for reason in base["reasons"]:
        st.caption(reason)
    if base["status"] == "scored":
        st.subheader("Classement")
        st.caption(f"{base['criteria_used']} critères utilisés · Score relatif aux catégories sélectionnées")
        st.dataframe(pd.DataFrame([{"Rang": row["rank"], "Catégorie": labels[row["entity"]], "Score /100": row["score"]}
                                   for row in base["ranking"]]), hide_index=True)
        st.subheader("Sensibilité aux poids")
        st.caption("Le rang change dans au moins un scénario." if result["unstable"] else "Le rang est stable sur les perturbations testées.")
        st.dataframe(pd.DataFrame([{"Critère": names[case["indicator"]], "Variation (%)": case["delta_pct"],
                                   "Rangs": " · ".join(f"{entry['rank']} {labels[entry['entity']]}" for entry in case["ranking"]),
                                   "Changement": case["changed"]} for case in result["scenarios"]]), hide_index=True)
    for row in sources.values():
        source(row)
    st.caption("Les effectifs déclarés décrivent une population statistique. Une décision d’investissement exige des informations propres au projet.")


with st.spinner("Lecture du catalogue…"):
    _catalog = api("indicators")
if _catalog:
    comparator(_catalog)
else:
    st.info("Aucun indicateur disponible dans le catalogue du comparateur.")
