"""Page générique d'un secteur : une question, ses chiffres clés, son évolution, sa répartition,
trois enseignements sourcés, puis les sources.

Tous les chiffres viennent de ``/api/sectors/{id}/overview`` (calcul déterministe côté API).
"""

import altair as alt
import pandas as pd
import streamlit as st

from frontend.core import (
    benchmark_period_label,
    explain_chart_panel,
    format_number,
    projection_margin,
    quarter_label,
    safe_api,
)
from frontend.design import tokens as t
from frontend.design.components import (
    caveat_note,
    chart_card,
    insight_card,
    kpi_card,
    page_header,
    source_badge,
)

SECTOR_KEY = "sector_id"
TREND_WORDS = {"hausse": "en hausse", "baisse": "en baisse", "stable": "stable"}


def choose_sector(sectors: list[dict]) -> dict:
    ids = [item["id"] for item in sectors]
    requested = st.query_params.get("secteur")
    if requested in ids and SECTOR_KEY not in st.session_state:
        st.session_state[SECTOR_KEY] = requested
    if st.session_state.get(SECTOR_KEY) not in ids:
        st.session_state[SECTOR_KEY] = ids[0]
    labels = {item["id"]: item["label"] + ("" if item["status"] == "disponible" else " · en préparation")
              for item in sectors}
    chosen = st.selectbox("Secteur", ids, format_func=labels.get, key=SECTOR_KEY)
    st.query_params["secteur"] = chosen
    return next(item for item in sectors if item["id"] == chosen)


def kpi_row(kpis: list[dict]) -> None:
    shown = [kpi for kpi in kpis if kpi.get("latest")]
    if not shown:
        return
    for slot, kpi in zip(st.columns(len(shown)), shown, strict=True):
        change = kpi.get("change")
        trend = kpi.get("trend")
        sub = kpi["latest"]["label"]
        if trend:
            sub += f" · tendance {TREND_WORDS[trend['direction']]}"
        delta = (change["value"], f"{change['display']} vs {change['from_label']}") if change else None
        kpi_card(slot, kpi["short"], kpi["latest"]["display"], sub, delta=delta, direction=kpi["direction"])


def evolution_chart(kpi: dict) -> None:
    frame = pd.DataFrame(kpi["series"])
    if frame.empty:
        return
    frame["period"] = pd.to_datetime(frame["period"])
    frame["Série"] = "Valeur publiée"
    layers = []
    smoothed = pd.DataFrame(kpi.get("smoothed") or [])
    if not smoothed.empty:
        smoothed["period"] = pd.to_datetime(smoothed["period"])
        smoothed["Série"] = "Moyenne mobile sur un an"
        frame = pd.concat([frame, smoothed])
    unit = kpi["unit"] or "indice"
    colors = alt.Scale(domain=["Valeur publiée", "Moyenne mobile sur un an"], range=[t.OBSERVED, t.CATEGORICAL[0]])
    base = alt.Chart(frame).encode(
        x=alt.X("period:T", title=None, axis=alt.Axis(format="%Y", grid=False)),
        y=alt.Y("value:Q", title=unit, scale=alt.Scale(zero=False)),
        color=alt.Color("Série:N", scale=colors, legend=alt.Legend(orient="top", title=None)),
        strokeDash=alt.StrokeDash("Série:N", scale=alt.Scale(domain=["Valeur publiée", "Moyenne mobile sur un an"],
                                                               range=[[1, 0], [5, 4]]), legend=None),
        tooltip=[alt.Tooltip("Série:N"), alt.Tooltip("period:T", title="Période", format="%b %Y"),
                 alt.Tooltip("value:Q", title=unit, format=",.2f")],
    )
    layers.append(base.mark_line(strokeWidth=2))
    unusual = pd.DataFrame(kpi.get("anomalies") or [])
    if not unusual.empty:
        unusual["period"] = pd.to_datetime(unusual["period"])
        layers.append(alt.Chart(unusual).mark_point(size=140, filled=False, strokeWidth=2, color=t.INK).encode(
            x="period:T", y="value:Q",
            tooltip=[alt.Tooltip("label:N", title="Point atypique"), alt.Tooltip("display:N", title="Publié"),
                     alt.Tooltip("expected_display:N", title="Attendu (tendance + saison)")]))
    st.altair_chart(alt.layer(*layers).properties(height=320).interactive(), width="stretch")
    reading = []
    under = kpi.get("underlying")
    if under and under.get("display"):
        reading.append(f"Tendance de fond, hors effets saisonniers ({under['from_label']} → {under['label']}) : "
                       f"{under['display']}.")
    if not unusual.empty:
        reading.append("○ point atypique, nettement à l'écart de la tendance et de la saison : "
                       + ", ".join(unusual["label"].tolist()) + ".")
    if reading:
        st.caption(" ".join(reading))


def cut_chart(cut: dict) -> None:
    frame = pd.DataFrame(cut["items"])
    tooltip = [alt.Tooltip("label:N", title="Catégorie"), alt.Tooltip("display:N", title="Valeur")]
    if frame["share_pct"].notna().any():
        tooltip.append(alt.Tooltip("share_pct:Q", title="Part du total national (%)", format=".1f"))
    chart = alt.Chart(frame).mark_bar(color=t.ACCENT, cornerRadiusEnd=4).encode(
        x=alt.X("value:Q", title=cut["unit"] or None, axis=alt.Axis(format="~s")),
        y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
        tooltip=tooltip,
    ).properties(height=max(160, 28 * len(frame)))
    st.altair_chart(chart, width="stretch")


def unemployment_projection(overview: dict) -> None:
    """Emploi : projection du trimestre suivant, toujours accompagnée de sa marge d'erreur habituelle."""
    headline = overview["headline"]
    benchmark = safe_api("ml/chomage/benchmark")
    margin = projection_margin((benchmark or {}).get("results"))
    forecast = safe_api("ml/chomage/predict", body={"observed_quarter": headline["latest"]["period"],
                                                    "observed_rate_pct": headline["latest"]["value"]})
    if not forecast or margin is None:
        return
    with chart_card("Et au trimestre suivant ?",
                    "La projection reconduit le dernier taux publié : c'est un repère, pas une prévision de conjoncture."):
        left, right = st.columns(2)
        period = quarter_label(pd.to_datetime(forecast["forecast_quarter"]))
        kpi_card(left, f"Projection · {period}", f"{format_number(forecast['forecast_rate_pct'])} %",
                 "Expérimental", accent=True)
        kpi_card(right, "Marge d'erreur habituelle", f"± {format_number(round(margin, 2))} pt",
                 f"Écart moyen constaté sur {benchmark_period_label(benchmark.get('test', ''))}")


def planned_sector(sector: dict) -> None:
    caveat_note("Ce secteur est en préparation : aucune donnée certifiée n'est encore publiée dans Beyond Numbers. "
                "Aucun chiffre n'est affiché tant que la source n'a pas passé les contrôles du Gold.")
    if sector.get("missing"):
        st.markdown("**Données attendues**")
        for item in sector["missing"]:
            st.markdown(f"- {item}")


def sector_page() -> None:
    catalogue = safe_api("sectors")
    if not catalogue or not catalogue.get("items"):
        page_header("Secteurs", "Explorer un secteur")
        st.warning("Le catalogue des secteurs est indisponible pour le moment (service de données injoignable).")
        return
    sector = choose_sector(catalogue["items"])
    page_header(sector["label"], sector["question"])
    if sector["status"] != "disponible":
        planned_sector(sector)
        return
    with st.spinner("Lecture des données du secteur…"):
        overview = safe_api(f"sectors/{sector['id']}/overview", timeout=30)
    if not overview or overview["sector"]["status"] != "disponible" or not overview.get("headline"):
        planned_sector(sector)
        return
    headline = overview["headline"]
    st.caption(f"Dernière donnée : {headline['latest']['label']} · calculs déterministes sur les données "
               "officielles certifiées (data.gov.ma).")
    kpi_row(overview["kpis"])

    with chart_card(f"{headline['label']} : comment a-t-il évolué ?",
                    f"Source : {headline['source']['label'] if headline.get('source') else '—'}"
                    + (" · pointillé : moyenne mobile sur un an" if headline.get("smoothed") else "")):
        evolution_chart(headline)
    with st.container(border=True):
        explain_chart_panel(f"sector-{sector['id']}", f"Évolution · {headline['label']}"[:200],
                            [{**headline["query"], "label": headline["label"][:160]}])

    if sector["id"] == "emploi":
        unemployment_projection(overview)
        st.page_link("views/chomage_detail.py", label="Explorer les taux de chômage en détail",
                     icon=":material/query_stats:")

    cuts = [cut for cut in (overview.get("breakdown"), overview.get("ranking")) if cut and cut["items"]]
    if cuts:
        for column, cut in zip(st.columns(len(cuts), gap="medium"), cuts, strict=True):
            with column, chart_card(f"{cut['label']} · {cut['period_label']}",
                                    f"Source : {cut['source']['label'] if cut.get('source') else '—'}"):
                cut_chart(cut)

    if overview["insights"]:
        st.subheader("Ce qu'il faut retenir", anchor=False)
        for column, insight in zip(st.columns(len(overview["insights"])), overview["insights"], strict=True):
            insight_card(insight["text"], insight.get("figure"),
                         (insight.get("source") or {}).get("label"), slot=column)

    for caveat in overview["sector"].get("caveats", []):
        caveat_note(caveat)
    for warning in overview.get("warnings", []):
        st.caption("Limite : " + warning)
    if overview["sources"]:
        st.markdown("**Sources**")
        for item in overview["sources"]:
            source_badge(item["label"], item.get("url"))
    st.caption(overview.get("method", ""))


sector_page()
