"""Page « Emploi & chômage » (exploration détaillée des taux HCP et projection)."""

import altair as alt
import pandas as pd
import streamlit as st

from frontend.core import (
    UNEMPLOYMENT_BENCHMARK_CATEGORY,
    UNEMPLOYMENT_BENCHMARK_SERIES,
    api,
    benchmark_period_label,
    explain_chart_panel,
    format_number,
    projection_margin,
    projection_reliability,
    quarter_label,
    safe_api,
)
from frontend.design import tokens as t
from frontend.design.components import kpi_card, page_header, panel_title


def fetch_gold_observations(indicator):
    rows = []
    offset = 0
    while True:
        batch = api("gold/observations", {
            "domain": "HCP_Chomage", "indicator": indicator, "limit": 500, "offset": offset,
        })
        rows.extend(batch["items"])
        if not batch.get("has_more"):
            break
        offset += 500
    return rows


def unemployment_page():
    page_header("Emploi & chômage", "Les taux de chômage en détail",
                "Séries officielles du HCP (data.gov.ma) et projection du trimestre suivant, avec sa marge d’erreur habituelle.")

    items = api("gold/indicators", {"domain": "HCP_Chomage", "limit": 500})["items"]
    indicators = {row["indicator_key"]: row["indicator"] for row in items}
    if not indicators:
        st.info("Aucun indicateur chômage Gold disponible.")
        return

    indicator_keys = list(indicators)
    default_indicator = (
        indicator_keys.index(UNEMPLOYMENT_BENCHMARK_SERIES)
        if UNEMPLOYMENT_BENCHMARK_SERIES in indicator_keys else 0
    )
    indicator_slot, filter_slot_one, filter_slot_two = st.columns([1.35, 1.65, 1])
    indicator = indicator_slot.selectbox(
        "Indicateur HCP", indicator_keys, index=default_indicator,
        format_func=indicators.__getitem__, key="unemployment-indicator",
    )
    rows = fetch_gold_observations(indicator)
    if not rows:
        st.info("Aucune observation disponible pour cet indicateur.")
        return

    frame = pd.DataFrame(rows)
    filter_slots = [filter_slot_one, filter_slot_two]
    additional_filter_slots = []
    filter_index = 0
    comparison_dimension = None
    comparison_values = []
    applied_filters = {}
    for column, label in (
        ("category", "Population et milieu"),
        ("frequency", "Fréquence"),
        ("geography", "Territoire"),
        ("sector", "Secteur"),
        ("unit", "Unité"),
    ):
        if column not in frame:
            continue
        values = frame[column].fillna("").astype(str)
        options = sorted(values.unique())
        if len(options) <= 1:
            continue
        if filter_index < len(filter_slots):
            slot = filter_slots[filter_index]
        else:
            extra_index = filter_index - len(filter_slots)
            if extra_index % 3 == 0:
                additional_filter_slots = st.columns(3)
            slot = additional_filter_slots[extra_index % 3]
        default_index = (
            options.index(UNEMPLOYMENT_BENCHMARK_CATEGORY)
            if column == "category"
            and indicator == UNEMPLOYMENT_BENCHMARK_SERIES
            and UNEMPLOYMENT_BENCHMARK_CATEGORY in options
            else 0
        )
        if column == "category":
            selected_values = slot.multiselect(
                "Taux à afficher · jusqu’à 4", options, default=[options[default_index]], max_selections=4,
                format_func=lambda value: value or "Sans ventilation", key="unemployment-filter-category",
                help="Choisissez jusqu’à quatre catégories HCP pour comparer leurs taux sur le même graphique.",
            )
            if not selected_values:
                st.info("Choisissez au moins un taux pour afficher la série.")
                return
            comparison_dimension = column
            comparison_values = list(selected_values)
            frame = frame.loc[frame[column].fillna("").astype(str).isin(selected_values)]
        else:
            selected = slot.selectbox(
                label, options, index=default_index,
                format_func=lambda value: value or "Sans ventilation", key=f"unemployment-filter-{column}",
            )
            frame = frame.loc[frame[column].fillna("").astype(str).eq(selected)]
            applied_filters[column] = selected
        filter_index += 1

    frame = frame.assign(
        starts_on=pd.to_datetime(frame["starts_on"]),
        value=pd.to_numeric(frame["value"], errors="coerce"),
    ).dropna(subset=["value"]).sort_values("starts_on")
    if frame.empty:
        st.info("Aucune valeur publiée pour cette combinaison de filtres.")
        return

    unit = str(frame["unit"].iloc[0])
    display_unit = "%" if unit.upper() in {"%", "POURCENTAGE"} else unit
    delta_suffix = "pt" if display_unit == "%" else display_unit
    frequency = str(frame["frequency"].iloc[0]).lower()

    def unemployment_period_label(value):
        if frequency in {"quarterly", "quarter"}:
            return quarter_label(value)
        if frequency in {"monthly", "month"}:
            return value.strftime("%b %Y")
        return str(value.year)

    comparison_mode = comparison_dimension is not None and len(comparison_values) > 1
    start_label = unemployment_period_label(frame["starts_on"].min())
    latest = frame.iloc[-1]
    latest_label = unemployment_period_label(latest["starts_on"])

    eligible = (
        indicator == UNEMPLOYMENT_BENCHMARK_SERIES
        and not comparison_mode
        and frame["starts_on"].is_unique
        and frame["frequency"].eq("quarterly").all()
        and frame["category"].fillna("").eq(UNEMPLOYMENT_BENCHMARK_CATEGORY).all()
        and frame["unit"].isin(["%", "POURCENTAGE"]).all()
    )
    benchmark = safe_api("ml/chomage/benchmark") if eligible else None
    results = (benchmark or {}).get("results") or []
    forecast = None
    if eligible:
        forecast = safe_api("ml/chomage/predict", body={
            "observed_quarter": latest["starts_on"].date().isoformat(),
            "observed_rate_pct": float(latest["value"]),
        })

    # Cartes KPI
    published_values = [value for value in comparison_values
                        if comparison_dimension and frame[comparison_dimension].eq(value).any()]
    if comparison_mode and published_values:
        summary = st.columns(len(published_values))
        for slot, series_name in zip(summary, published_values, strict=False):
            series = frame.loc[frame[comparison_dimension].eq(series_name)]
            series_latest = series.iloc[-1]
            series_delta = (float(series_latest["value"]) - float(series.iloc[-2]["value"])) if len(series) > 1 else None
            kpi_card(slot, series_name, f"{format_number(series_latest['value'])} {display_unit}",
                     f"Dernière donnée · {unemployment_period_label(series_latest['starts_on'])}",
                     delta=(series_delta, f"{format_number(series_delta)} {delta_suffix}") if series_delta is not None else None)
    elif frame["starts_on"].is_unique:
        previous = frame.iloc[-2] if len(frame) > 1 else None
        delta_value = float(latest["value"]) - float(previous["value"]) if previous is not None else None
        card_count = 4 if forecast else 3
        k1, *others = st.columns(card_count)
        k2 = others.pop(0) if forecast else None
        k3, k4 = others
        kpi_card(k1, "Dernier taux publié", f"{format_number(latest['value'])} {display_unit}", latest_label,
                 delta=(delta_value, f"{format_number(delta_value)} {delta_suffix}") if delta_value is not None else None)
        if forecast:
            forecast_period = pd.to_datetime(forecast["forecast_quarter"])
            kpi_card(k2, "Prévision T+1", f"{format_number(forecast['forecast_rate_pct'])} %",
                     f"{quarter_label(forecast_period)} · reconduction du dernier taux", accent=True)
        margin = projection_margin(results)
        if margin is not None:
            kpi_card(k3, "Marge d’erreur habituelle", f"± {format_number(round(margin, 2))} pt",
                     "Écart moyen observé entre projection et taux publié")
            kpi_card(k4, "Fiabilité de la projection", projection_reliability(margin),
                     f"Vérifiée sur {benchmark_period_label(benchmark.get('test', ''))}")
        else:
            kpi_card(k3, "Points observés", len(frame), f"{start_label} → {latest_label}")
            kpi_card(k4, "Fréquence", {"quarterly": "Trimestrielle", "quarter": "Trimestrielle", "monthly": "Mensuelle",
                                       "month": "Mensuelle", "annual": "Annuelle", "yearly": "Annuelle",
                                       "year": "Annuelle"}.get(frequency, frequency), "Source : HCP")

    # Pas de panneau latéral vide : sans comparaison ni benchmark, le graphe prend toute la largeur.
    if comparison_mode or results:
        chart_column, model_column = st.columns([1.6, 1], gap="medium")
    else:
        chart_column, model_column = st.container(), None
    with chart_column:
        with st.container(border=True):
            panel_title("Évolution des taux sélectionnés" if comparison_mode else "Historique et prévision")
            line_series_ok = (
                frame.groupby(comparison_dimension)["starts_on"].nunique()
                .eq(frame.groupby(comparison_dimension).size()).all()
                if comparison_mode else frame["starts_on"].is_unique
            )
            x_axis = alt.X("starts_on:T", title=None, scale=alt.Scale(padding=16), axis=alt.Axis(
                format="%Y", grid=False, labelColor=t.MUTED, domainColor=t.LINE))
            y_axis = alt.Y("value:Q", title=display_unit, scale=alt.Scale(zero=False), axis=alt.Axis(
                gridColor=t.GRID, labelColor=t.MUTED, titleColor=t.MUTED))
            period_tip = alt.Tooltip("starts_on:T", title="Période", format="%b %Y")
            value_tip = alt.Tooltip("value:Q", title=display_unit, format=",.2f")
            if line_series_ok and comparison_mode:
                base_chart = alt.Chart(frame).encode(
                    x=x_axis, y=y_axis,
                    color=alt.Color(f"{comparison_dimension}:N", title=None,
                                    scale=alt.Scale(range=t.CATEGORICAL), legend=alt.Legend(orient="top")),
                    tooltip=[alt.Tooltip(f"{comparison_dimension}:N", title="Série"), period_tip, value_tip],
                )
                chart = base_chart.mark_line(strokeWidth=2.4) + base_chart.mark_point(filled=True, size=26)
            elif line_series_ok:
                observed = frame.assign(Série="Observé")
                base_chart = alt.Chart(observed).encode(x=x_axis, y=y_axis, tooltip=[period_tip, value_tip])
                layers = [
                    base_chart.mark_line(color=t.OBSERVED, strokeWidth=2.4),
                ]
                if benchmark and benchmark.get("validation"):
                    try:
                        start_year = int(str(benchmark["validation"])[:4])
                        band = pd.DataFrame([{"start": pd.Timestamp(year=start_year, month=1, day=1),
                                              "end": frame["starts_on"].max()}])
                        layers.insert(0, alt.Chart(band).mark_rect(color=t.HIGHLIGHT_BAND).encode(x="start:T", x2="end:T"))
                    except ValueError:
                        pass
                if forecast:
                    forecast_frame = pd.DataFrame([
                        {"starts_on": latest["starts_on"], "value": float(latest["value"])},
                        {"starts_on": pd.to_datetime(forecast["forecast_quarter"]),
                         "value": float(forecast["forecast_rate_pct"])},
                    ])
                    layers.append(alt.Chart(forecast_frame).mark_line(
                        color=t.PROJECTION, strokeWidth=2.4, strokeDash=[5, 4]).encode(x="starts_on:T", y="value:Q"))
                    layers.append(alt.Chart(forecast_frame.tail(1)).mark_point(
                        color=t.PROJECTION, filled=True, size=80, opacity=1).encode(
                        x="starts_on:T", y="value:Q", tooltip=[period_tip, value_tip]))
                chart = alt.layer(*layers)
            else:
                st.info("Certaines périodes se répètent dans une même série ; elles restent affichées en points.")
                color = (alt.Color(f"{comparison_dimension}:N", title=None, scale=alt.Scale(range=t.CATEGORICAL))
                         if comparison_mode else alt.value(t.ACCENT))
                chart = alt.Chart(frame).mark_circle(size=60, opacity=0.85).encode(
                    x=x_axis, y=y_axis, color=color, tooltip=[period_tip, value_tip])
            st.altair_chart(chart.properties(height=340, background=t.SURFACE).interactive(), width="stretch")
            legend = "Observé" + (" · Prévision T+1 en pointillé orange" if forecast else "")
            if benchmark:
                legend += " · zone grisée : période de vérification de la projection"
            st.caption(f"{legend}. Source : HCP · {len(frame)} observations · {start_label} à {latest_label}")

    if model_column is not None:
        with model_column, st.container(border=True):
            if comparison_mode:
                panel_title("Dernières valeurs publiées")
                comparison_rows = []
                for series_name in published_values:
                    series = frame.loc[frame[comparison_dimension].eq(series_name)]
                    series_latest = series.iloc[-1]
                    series_delta = (float(series_latest["value"]) - float(series.iloc[-2]["value"])) if len(series) > 1 else None
                    comparison_rows.append({
                        "Série": series_name,
                        "Dernier taux": f"{format_number(series_latest['value'])} {display_unit}",
                        "Période": unemployment_period_label(series_latest["starts_on"]),
                        "Écart précédent": f"{format_number(series_delta)} {delta_suffix}" if series_delta is not None else "—",
                    })
                st.dataframe(pd.DataFrame(comparison_rows), hide_index=True, width="stretch")
                st.caption("Même indicateur et même fréquence HCP ; chaque évolution reste associée à sa catégorie.")
            elif results:
                panel_title("Fiabilité de la projection")
                margin = projection_margin(results)
                if margin is not None:
                    st.markdown(
                        f"Sur {benchmark_period_label(benchmark.get('test', ''))}, la projection s’est écartée "
                        f"en moyenne de **{format_number(round(margin, 2))} point** du taux finalement publié.")
                    st.caption("La projection reconduit le dernier taux publié : c’est un repère, pas une prévision "
                               "de conjoncture.")
                st.markdown('<div class="bn-note">Projection expérimentale : à lire avec sa marge d’erreur, '
                            'jamais comme un chiffre officiel.</div>', unsafe_allow_html=True)

    explain_column, data_column = st.columns(2, gap="medium")
    with explain_column:
        with st.container(border=True):
            chart_title = ("Évolution des taux sélectionnés" if comparison_mode else "Historique") + \
                f" · {indicators[indicator]}"
            chart_series = [
                {"domain": "HCP_Chomage", "indicator": indicator, "label": value or "Sans ventilation",
                 **applied_filters, "category": value}
                for value in comparison_values
            ] if comparison_values else [
                {"domain": "HCP_Chomage", "indicator": indicator, "label": indicators[indicator][:160],
                 **applied_filters}
            ]
            explain_chart_panel("unemployment", chart_title, chart_series)
    with data_column:
        with st.container(border=True):
            panel_title("Observations et traçabilité")
            display_columns = [c for c in ("starts_on", "value", "category", "frequency", "unit") if c in frame.columns]
            display = frame[display_columns].rename(columns={
                "starts_on": "Période", "value": "Valeur", "category": "Population et milieu",
                "frequency": "Fréquence", "unit": "Unité",
            })
            provenance_columns = [c for c in ("source_url", "resource_id", "dataset_id", "sha256", "source_locator")
                                  if c in frame.columns]
            st.caption(f"{len(frame)} points · ressource HCP publiée sur data.gov.ma")
            with st.expander("Afficher le tableau"):
                st.dataframe(display, hide_index=True, width="stretch")
                if provenance_columns:
                    st.markdown("**Traçabilité de la ressource**")
                    st.dataframe(frame[provenance_columns].drop_duplicates(), hide_index=True, width="stretch")
            if forecast:
                with st.expander("Traçabilité de la prévision"):
                    st.write(f"Référence d’exécution : {forecast.get('benchmark_mlflow_run_id')}")
                    st.write(f"Empreinte SHA-256 des données de vérification : {forecast.get('benchmark_dataset_sha256')}")


unemployment_page()
