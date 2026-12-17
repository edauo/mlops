"""Page « Observatoire » : tous les indicateurs Gold, par domaine."""

import altair as alt
import streamlit as st

from frontend import gold_observatory as gold_obs
from frontend.core import (
    api,
    explain_chart_panel,
    format_number,
    observation_table,
    period_label,
    source,
)
from frontend.design import tokens as t
from frontend.design.components import page_header, panel_title


def observatory_gold_slice():
    """Selections and data of the Observatoire, read from the Gold API (all published domains)."""
    domains = {row["domain"]: row for row in gold_obs.load_domains(api)}
    if not domains:
        st.info("Aucun domaine n’est publié dans le Gold.")
        st.stop()
    domain = st.selectbox("Domaine", list(domains), key="observatory-domain",
                          format_func=lambda d: f"{d.replace('_', ' ')} · {format_number(domains[d]['observations'])} obs.")
    indicators = {item["indicator_key"]: item for item in gold_obs.load_indicators(api, domain)}
    if not indicators:
        st.info("Aucun indicateur publié pour ce domaine.")
        st.stop()
    names = {key: gold_obs.indicator_label(item) for key, item in indicators.items()}
    indicator = st.selectbox("Indicateur", list(names), format_func=names.get, key="observatory-indicator")
    meta = indicators[indicator]
    grain, periods = gold_obs.candidate_periods(meta)
    period = st.selectbox("Période", periods, format_func=lambda p: period_label(p, grain))
    with st.spinner("Lecture des observations…"):
        raw_rows, capped = gold_obs.load_period(api, domain, indicator, period, grain)
    filter_one, filter_two = st.columns(2)
    dimension = filter_one.selectbox("Ventilation", gold_obs.available_dimensions(raw_rows) or ["national"],
                                     format_func=gold_obs.DIMENSION_LABELS.get, key="observatory-dimension")
    filter_two.caption(f"Fréquence · {gold_obs.GRAIN_LABELS.get(grain, grain)}")
    raw_rows = gold_obs.rows_for_dimension(raw_rows, dimension)
    filters = {}
    for other in gold_obs.DIMENSIONS:
        values = sorted({row[other] for row in raw_rows if other != dimension and row.get(other)})
        if values:
            choice = st.selectbox(f"Préciser · {gold_obs.DIMENSION_LABELS[other]}", values + ["(toutes)"],
                                  format_func=gold_obs.entity_label, key=f"observatory-filter-{other}")
            if choice != "(toutes)":
                filters[other] = choice
                raw_rows = [row for row in raw_rows if row.get(other) == choice]
    rows = [gold_obs.to_observation(row, dimension) for row in raw_rows]
    labels = {row["entity_code"]: row["entity_label"] for row in rows}
    selected = st.multiselect(gold_obs.DIMENSION_LABELS[dimension] + " à afficher", list(labels),
                              format_func=labels.get, placeholder="Toutes les catégories")
    items = [row for row in rows if not selected or row["entity_code"] in selected]
    result = {"items": items[:500], "has_more": capped or len(items) > 500}
    return domain, indicator, names, meta, grain, periods, period, dimension, labels, selected, result, filters


def observatory(catalog=None):
    page_header("Explorer", "Observatoire économique",
                "Indicateurs officiels publiés dans le Gold (tous les domaines), avec leur source data.gov.ma.")
    (domain, indicator, names, meta, grain, periods, period, dimension, labels, selected,
     result, filters) = observatory_gold_slice()
    observations = result["items"]
    if not observations:
        st.info("Aucune observation pour ces filtres.")
    else:
        st.subheader(f"{names[indicator]} · {period_label(period, grain)}")
        data = observation_table(observations)
        published = data[data["Statut"] == "Observée"]
        if not published.empty:
            category_col = next(column for column in published.columns if column.startswith("Cat"))
            unit_col = next(column for column in published.columns if column.startswith("Unit"))
            period_col = next(column for column in published.columns if column.startswith("P"))
            values = published["Valeur"].dropna()
            highest = published.loc[published["Valeur"].idxmax()]
            lowest = published.loc[published["Valeur"].idxmin()]
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Catégories observées", len(values))
            k2.metric("Valeur médiane", f"{format_number(values.median())} {observations[0]['unit']}")
            k3.metric("Valeur la plus élevée", str(highest[category_col]), format_number(highest["Valeur"]))
            k4.metric("Valeur la plus basse", str(lowest[category_col]), format_number(lowest["Valeur"]))

            ranking, composition, distribution = st.tabs(
                ["Classement", "Répartition affichée", "Distribution des valeurs"]
            )
            with ranking:
                chart = alt.Chart(published).mark_bar(color=t.ACCENT, cornerRadiusEnd=4).encode(
                    x=alt.X("Valeur:Q", title=observations[0]["unit"]),
                    y=alt.Y(f"{category_col}:N", sort="-x", title=None),
                    tooltip=[category_col, "Valeur", unit_col, period_col],
                ).properties(height=max(220, len(published) * 30))
                st.altair_chart(chart, width="stretch")
            with composition:
                chart = alt.Chart(published).mark_arc(innerRadius=65).encode(
                    theta=alt.Theta("Valeur:Q", stack=True),
                    color=alt.Color(f"{category_col}:N", legend=alt.Legend(title=None), scale=alt.Scale(scheme="tealblues")),
                    tooltip=[category_col, "Valeur", unit_col, period_col],
                ).properties(height=360)
                st.altair_chart(chart, width="stretch")
                st.caption("Parts calculées uniquement sur les catégories affichées. Elles ne représentent ni une part du PIB ni une mesure de rentabilité.")
            with distribution:
                chart = alt.Chart(published).mark_bar(color=t.PROJECTION).encode(
                    x=alt.X("Valeur:Q", bin=alt.Bin(maxbins=8), title=observations[0]["unit"]),
                    y=alt.Y("count():Q", title="Nombre de catégories"),
                    tooltip=[alt.Tooltip("count():Q", title="Catégories")],
                ).properties(height=320)
                st.altair_chart(chart, width="stretch")
                st.caption("Chaque barre regroupe les catégories dont la valeur observée tombe dans l’intervalle indiqué.")

            shown = [row for row in observations if row.get("status") == "observed" and row.get("value") is not None]
            with st.container(border=True):
                if len(shown) > 30:
                    panel_title("Expliquer ce graphe")
                    st.caption(f"{len(shown)} catégories affichées : choisissez-en 30 au plus pour obtenir une explication.")
                else:
                    ranking_series, used_labels = [], set()
                    for row in shown:
                        label = str(row["entity_label"])[:140]
                        if label in used_labels:
                            label = f"{label} ({row['entity_code']})"[:160]
                        used_labels.add(label)
                        spec = {"domain": domain, "indicator": indicator, "label": label, **filters}
                        if dimension in gold_obs.DIMENSIONS:
                            spec[dimension] = row["entity_code"]
                        else:  # valeur nationale : aucune ventilation native
                            spec.update(geography="", sector="", category="")
                        ranking_series.append(spec)
                    explain_chart_panel("observatory-ranking",
                                        f"Classement · {names[indicator]} · {period_label(period, grain)}"[:200],
                                        ranking_series, start=period, end=gold_obs.period_end(period, grain),
                                        mode="snapshot")
        st.dataframe(data, hide_index=True, column_config={"Ressource": st.column_config.LinkColumn()})
        if result["has_more"]:
            st.info("Les 500 premières observations sont affichées. Affinez les filtres.")
        source(observations[0])
    st.caption(gold_obs.indicator_definition(meta))
    for note in gold_obs.LIMITATIONS:
        st.caption(note)
    st.subheader("Évolution historique")
    if len(periods) < 2:
        st.info(f"Une seule période est disponible ({period_label(period, grain)}). Les variations temporelles sont indisponibles.")
        return
    entity = st.selectbox("Catégorie de la série", selected or list(labels), format_func=labels.get)
    if entity:
        series = gold_obs.load_series(api, domain, indicator, dimension, entity, filters)
        if series["reason"]:
            st.info(series["reason"])
        if series["missing_periods"]:
            st.caption("Périodes absentes · " + ", ".join(period_label(p, grain) for p in series["missing_periods"]))
        if series["items"] and series["compatible"]:
            data = observation_table(series["items"])
            if series["metrics"]:
                st.line_chart(data.set_index("Période")["Valeur"], y_label=series["items"][0]["unit"])
                for key, label in (("absolute", "Écart absolu"), ("relative_pct", "Variation (%)"), ("cagr_pct", "CAGR (%)")):
                    value = series["metrics"][key]
                    st.caption(f"{label} · {format_number(value) if value is not None else 'Indisponible'}")
            else:
                st.dataframe(data, hide_index=True)
            source(series["items"][-1])
            if series["metrics"]:
                chart_series = {"domain": domain, "indicator": indicator,
                                "label": str(labels.get(entity, entity))[:160], **filters}
                if dimension in gold_obs.DIMENSIONS:
                    chart_series[dimension] = entity
                else:  # série nationale : aucune ventilation native
                    chart_series.update(geography="", sector="", category="")
                with st.container(border=True):
                    explain_chart_panel("observatory-history", f"Évolution · {names[indicator]}"[:200],
                                        [chart_series])


observatory()
