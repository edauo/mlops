"""Page interne (hors navigation) : suivi technique des modèles de projection."""

import altair as alt
import pandas as pd
import streamlit as st

from frontend.core import MODEL_LABELS, api, safe_api
from frontend.design import tokens as t
from frontend.design.components import page_header, panel_title


def models_page():
    page_header("Interne", "Suivi technique des modèles",
                "Benchmark de prévision du chômage, état du volet Machine Learning et traçabilité MLflow / DVC.")
    benchmark = safe_api("ml/chomage/benchmark")
    results = (benchmark or {}).get("results") or []
    if results:
        st.subheader("Benchmark chômage · horizon T+1")
        p1, p2, p3 = st.columns(3)
        p1.metric("Entraînement", benchmark.get("train", "—"))
        p2.metric("Validation", benchmark.get("validation", "—"))
        p3.metric("Diagnostic (test)", benchmark.get("test", "—"))
        if benchmark.get("protocol"):
            st.caption("Protocole : " + benchmark["protocol"])
        long_rows = []
        table_rows = []
        for result in results:
            name = MODEL_LABELS.get(result["model"], result["model"])
            long_rows += [{"Modèle": name, "Période": "Validation", "MAE": float(result["validation_mae"])},
                          {"Modèle": name, "Période": "Diagnostic", "MAE": float(result["test"]["mae"])}]
            table_rows.append({
                "Modèle": name,
                "MAE valid.": round(float(result["validation_mae"]), 3),
                "MAE diag.": round(float(result["test"]["mae"]), 3),
                "RMSE diag.": round(float(result["test"]["rmse"]), 3),
                "MASE diag.": round(float(result["test"]["mase"]), 3),
                "Paramètres": " · ".join(f"{key} {value}" for key, value in (result.get("params") or {}).items()) or "—",
            })
        chart_column, table_column = st.columns([1, 1.25], gap="medium")
        with chart_column:
            with st.container(border=True):
                panel_title("MAE par période (points)")
                chart = alt.Chart(pd.DataFrame(long_rows)).mark_bar(cornerRadiusEnd=3).encode(
                    y=alt.Y("Modèle:N", title=None),
                    yOffset="Période:N",
                    x=alt.X("MAE:Q", title="MAE (points)"),
                    color=alt.Color("Période:N", title=None, sort=["Validation", "Diagnostic"],
                                    scale=alt.Scale(domain=["Validation", "Diagnostic"], range=[t.SEQUENTIAL[1], t.ACCENT]),
                                    legend=alt.Legend(orient="top")),
                    tooltip=["Modèle", "Période", alt.Tooltip("MAE:Q", format=".3f")],
                ).properties(height=240)
                st.altair_chart(chart, width="stretch")
        with table_column:
            with st.container(border=True):
                panel_title("Métriques détaillées")
                st.dataframe(pd.DataFrame(table_rows), hide_index=True, width="stretch")
                st.caption("MAE et RMSE en points de pourcentage ; MASE sans unité. "
                           "Le diagnostic 2023–2025 a été réexécuté pendant le versionnement DVC : ce n’est pas un test inédit.")
        st.markdown('<div class="bn-note">Aucun modèle n’est promu. Random Forest et AutoML ne sont pas encore exposés par l’API.</div>',
                    unsafe_allow_html=True)
    else:
        st.info("Le benchmark chômage n’est pas disponible depuis l’API.")

    st.subheader("Machine Learning · état expérimental")
    status = api("ml/status")
    if status["model_available"]:
        st.success("Un modèle validé est disponible.")
    elif status["state"] == "assessment_not_run":
        st.info(status["message"])
    else:
        st.warning(status["message"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Observations auditées", status["rows"] if status["rows"] is not None else "—")
    c2.metric("Indicateurs", status["indicator_count"] if status["indicator_count"] is not None else "—")
    c3.metric("Périodes max. par série", status["max_periods_per_series"] if status["max_periods_per_series"] is not None else "—")
    st.caption(f"Décision de faisabilité : {status['decision']}")
    if status["recommendation"]:
        st.write(status["recommendation"])


models_page()
