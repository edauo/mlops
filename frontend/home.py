import html
import json
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import altair as alt
import pandas as pd
import streamlit as st

from app.config import Settings
from frontend import gold_observatory as gold_obs
from frontend import journey

LABELS = {"region": "Régions", "sector": "Secteurs"}
FREQUENCIES = {"year": "Annuelle", "quarter": "Trimestrielle", "month": "Mensuelle"}
UNEMPLOYMENT_BENCHMARK_SERIES = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le milieu (Trimestriel)"
UNEMPLOYMENT_BENCHMARK_CATEGORY = "Ensemble | National"
MODEL_LABELS = {"naive": "Naïve", "sarima": "SARIMA", "ridge": "Ridge", "rf": "Random Forest", "random_forest": "Random Forest"}
BASE = Settings().backend_url.rstrip("/")

PAGE_SECTIONS = {
    "EXPLORER": ["Vue d’ensemble", "Observatoire", "Comparateur"],
    "ACCOMPAGNER": ["Mon parcours"],
    "PRÉVOIR": ["Chômage & prévision", "Simulateur financier"],
    "COMPRENDRE": ["Assistant IA", "Sources & méthodologie"],
}
PAGES = [page for pages in PAGE_SECTIONS.values() for page in pages]
# Page interne (hors navigation) : suivi technique des modèles, atteint par ?page=interne-modeles.
INTERNAL_MODELS_PAGE = "interne-modeles"
LEGACY_PAGES = {"Accueil": "Vue d’ensemble", "Chômage et emploi": "Chômage & prévision",
                "Sources et méthodologie": "Sources & méthodologie"}

INK = "#17324a"
MUTED = "#4d6370"
TEAL = "#2f6f74"
TEAL_SOFT = "#a9c6c7"
ORANGE = "#d06b2f"
LINE = "#dfe7e4"
SERIES_COLORS = [TEAL, ORANGE, "#375d82", "#82966b"]


def _section_label_css():
    rules = []
    index = 1
    for label, pages in PAGE_SECTIONS.items():
        rules.append(
            f'[data-testid="stSidebar"] [role="radiogroup"] > :nth-child({index}) {{ margin-top: {"8px" if index == 1 else "30px"}; }}\n'
            f'[data-testid="stSidebar"] [role="radiogroup"] > :nth-child({index})::after {{ content: "{label}"; }}'
        )
        index += len(pages)
    return "\n".join(rules)


def apply_theme():
    """Thème « Cockpit clair », appliqué à toutes les pages."""
    st.markdown(f"""
    <style>
    :root {{ color-scheme: light; --bn-ink: {INK}; --bn-muted: {MUTED}; --bn-teal: {TEAL}; --bn-line: {LINE}; }}
    [data-testid="stAppViewContainer"] {{ background: #f5f7f6; color: var(--bn-ink); }}
    [data-testid="stHeader"] {{ background: rgba(245, 247, 246, .85); }}
    [data-testid="stMainBlockContainer"], .block-container {{ padding-top: 2.2rem; max-width: 1320px; }}
    h1, h2, h3, h4 {{ color: var(--bn-ink); letter-spacing: -.02em; }}
    [data-testid="stHeading"] h2 {{ font-size: 1.85rem; font-weight: 700; padding: .3rem 0 .1rem; }}
    [data-testid="stHeading"] h3 {{ font-size: 1.05rem; font-weight: 650; }}

    /* Cartes KPI */
    [data-testid="stMetric"] {{
      background: #fff; border: 1px solid var(--bn-line); border-radius: 14px; padding: 14px 16px;
    }}
    [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {{ color: var(--bn-muted) !important; font-size: .8rem; }}
    [data-testid="stMetricValue"] {{ color: var(--bn-ink); font-weight: 700; font-size: 1.6rem; }}

    /* Panneaux */
    [data-testid="stVerticalBlockBorderWrapper"] {{ background: #fff; border-color: var(--bn-line) !important; border-radius: 16px; }}
    [data-testid="stExpander"] {{ background: #fff; border: 1px solid var(--bn-line); border-radius: 14px; }}
    [data-testid="stDataFrame"], [data-testid="stTable"] {{ border: 1px solid var(--bn-line); border-radius: 12px; overflow: hidden; }}
    [data-testid="stAlert"] {{ border-radius: 12px; }}
    [data-testid="stTabs"] button[aria-selected="true"] {{ color: var(--bn-teal); }}

    /* Boutons */
    .stButton > button {{
      min-height: 42px; border: 1px solid var(--bn-teal); border-radius: 10px; background: var(--bn-teal);
      color: #fff; font-weight: 600; transition: background .15s ease;
    }}
    .stButton > button:hover {{ background: #24595d; border-color: #24595d; color: #fff; }}
    .stButton > button:focus-visible {{ outline: 3px solid rgba(47, 111, 116, .35); outline-offset: 2px; }}

    /* Champs */
    [data-testid="stWidgetLabel"] p {{ color: var(--bn-ink) !important; font-weight: 500; }}
    [data-baseweb="select"] > div, [data-baseweb="input"] > div {{
      background: #fff !important; border-color: #cfdbd8 !important; border-radius: 10px !important;
    }}
    [data-testid="stMultiSelect"] [data-baseweb="tag"] {{ background: #e6f0ee !important; color: var(--bn-ink) !important; border-radius: 7px !important; }}
    [data-testid="stMultiSelect"] [data-baseweb="tag"] span {{ color: var(--bn-ink) !important; }}

    /* Titres de section maison */
    .bn-kicker {{ color: var(--bn-teal); font-size: .74rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; margin: .4rem 0 -.6rem; }}
    .bn-kpi {{ background: #fff; border: 1px solid var(--bn-line); border-radius: 14px; padding: 14px 16px; margin-bottom: .6rem; box-sizing: border-box; }}
    .bn-kpi__label {{ color: var(--bn-muted); font-size: .8rem; }}
    .bn-kpi__value {{ color: var(--bn-ink); font-size: 1.6rem; font-weight: 700; margin-top: .2rem; line-height: 1.2; }}
    .bn-kpi__value.is-accent {{ color: var(--bn-teal); }}
    .bn-kpi__sub {{ color: var(--bn-muted); font-size: .78rem; margin-top: .15rem; }}
    .bn-kpi__delta {{ display: inline-block; font-size: .75rem; font-weight: 600; border-radius: 6px; padding: 1px 6px; margin-left: 6px; vertical-align: middle; }}
    .bn-kpi__delta.is-bad {{ background: #fbe9e7; color: #a5321f; }}
    .bn-kpi__delta.is-good {{ background: #e3f2ea; color: #23704b; }}
    /* Couleur principale : remplace le rouge par défaut de Streamlit */
    [data-baseweb="tag"], [data-tag] {{ background: #e6f0ee !important; color: var(--bn-ink) !important; border: 1px solid #cfe0dc; }}
    [data-baseweb="tag"] *, [data-tag] * {{ color: var(--bn-ink) !important; fill: var(--bn-ink) !important; }}
    [data-testid="stButtonGroup"] button[kind$="Active"], [data-testid="stButtonGroup"] button[aria-checked="true"] {{
      background: #e6f0ee !important; border-color: var(--bn-teal) !important; color: var(--bn-ink) !important;
    }}
    [data-testid="stButtonGroup"] button p {{ color: inherit !important; }}
    [data-testid="stCheckbox"] [data-baseweb="checkbox"] > span:first-child {{ border-color: var(--bn-teal) !important; }}
    [data-testid="stSlider"] [role="slider"] {{ background: var(--bn-teal) !important; }}
    [data-baseweb="select"] > div:focus-within, [data-baseweb="input"] > div:focus-within {{ border-color: var(--bn-teal) !important; }}
    .bn-section-kicker {{ color: var(--bn-muted); font-size: .7rem; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; margin: .2rem 0 .1rem; }}
    .bn-panel-title {{ color: var(--bn-ink); font-size: 1.02rem; font-weight: 650; margin-bottom: .35rem; }}
    .bn-note {{ background: #fbf3ea; color: #7a4313; border-radius: 10px; padding: .6rem .8rem; font-size: .82rem; line-height: 1.45; margin: .4rem 0; }}
    .bn-bars {{ display: flex; flex-direction: column; gap: .65rem; margin: .4rem 0 .2rem; }}
    .bn-bar-row {{ display: flex; justify-content: space-between; font-size: .86rem; color: var(--bn-ink); }}
    .bn-bar-row span:last-child {{ font-weight: 650; }}
    .bn-bar {{ height: 8px; border-radius: 4px; margin-top: 4px; }}

    /* Barre latérale */
    [data-testid="stSidebar"] {{ background: #fff !important; border-right: 1px solid var(--bn-line); }}
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {{ padding: 1rem .8rem 1.2rem; }}
    .bn-nav-brand {{ display: flex; align-items: center; gap: .7rem; margin: 0 .2rem 1.4rem; padding-bottom: .9rem; border-bottom: 1px solid #e6ecea; }}
    .bn-nav-mark {{ display: grid; place-items: center; width: 36px; height: 36px; flex: 0 0 36px; border-radius: 10px; background: var(--bn-ink); color: #fff; font-size: .8rem; font-weight: 700; }}
    .bn-nav-copy {{ display: flex; flex-direction: column; gap: .1rem; }}
    .bn-nav-copy strong {{ color: var(--bn-ink); font-size: .95rem; }}
    .bn-nav-copy small {{ color: var(--bn-muted); font-size: .62rem; font-weight: 600; letter-spacing: .08em; }}
    [data-testid="stSidebar"] [data-testid="stRadio"] > label {{ display: none; }}
    [data-testid="stSidebar"] [role="radiogroup"] {{ display: flex; flex-direction: column; gap: 2px !important; }}
    [data-testid="stSidebar"] [role="radiogroup"] > * {{ position: relative; }}
    [data-testid="stSidebar"] [role="radiogroup"] > *::after {{
      position: absolute; top: -22px; left: 10px; color: var(--bn-muted); font-size: .66rem; font-weight: 700; letter-spacing: .1em;
    }}
    [data-testid="stSidebar"] [role="radiogroup"] label {{
      width: 100%; min-height: 40px; box-sizing: border-box; padding: .45rem .65rem; border-radius: 9px; margin: 0;
      color: #3c5260; transition: background .15s ease;
    }}
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {{ background: #f1f5f4; }}
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{ background: #e6f0ee; color: var(--bn-ink); font-weight: 600; }}
    [data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child:not([data-testid]) {{ display: none !important; }}
    [data-testid="stSidebar"] [role="radiogroup"] > * {{ width: 100%; }}
    [data-testid="stSidebarHeader"] {{ height: 2.2rem; padding-bottom: 0; }}
    .bn-status {{ margin-top: 1.4rem; padding: .7rem .8rem; border-radius: 10px; background: #f3f6f5; font-size: .76rem; color: #3c5260; display: flex; flex-direction: column; gap: .35rem; }}
    .bn-dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }}
    {_section_label_css()}
    </style>
    """, unsafe_allow_html=True)


def page_header(kicker, title, description=None):
    st.markdown(f'<div class="bn-kicker">{kicker}</div>', unsafe_allow_html=True)
    st.header(title, anchor=False)
    if description:
        st.caption(description)


def kpi_card(slot, label, value, sub=None, delta=None, accent=False, higher_is_bad=True):
    """Carte KPI HTML : libellé, valeur, variation et sous-titre dans le même cadre."""
    delta_html = ""
    if delta is not None:
        value_delta, text = delta
        bad = (value_delta > 0) == higher_is_bad if value_delta else False
        arrow = "▲" if value_delta > 0 else ("▼" if value_delta < 0 else "■")
        delta_html = f'<span class="bn-kpi__delta {"is-bad" if bad else "is-good"}">{arrow} {html.escape(text)}</span>'
    sub_html = f'<div class="bn-kpi__sub">{html.escape(str(sub))}</div>' if sub else ""
    slot.markdown(
        f'<div class="bn-kpi"><div class="bn-kpi__label">{html.escape(label)}</div>'
        f'<div class="bn-kpi__value{" is-accent" if accent else ""}">{html.escape(str(value))}{delta_html}</div>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def render_sidebar_status():
    # The backend's LLM check may wait up to 5 s for the provider's model list.
    status = safe_api("assistant/status", timeout=8)
    if status is None:
        lines = [("#b42318", "API FastAPI · injoignable")]
    else:
        lines = [
            ("#2f8a5f", "API FastAPI · connectée"),
            ("#2f8a5f" if status.get("llm_available") else "#c98a1b",
             f"LLM · {'disponible' if status.get('llm_available') else 'indisponible'}"),
            ("#2f8a5f" if status.get("rag_index_available") else "#c98a1b",
             f"Index RAG · {'prêt' if status.get('rag_index_available') else 'absent'}"),
        ]
    items = "".join(f'<span><span class="bn-dot" style="background:{color}"></span>{text}</span>' for color, text in lines)
    st.sidebar.markdown(f'<div class="bn-status">{items}</div>', unsafe_allow_html=True)


def render_sidebar_brand():
    st.sidebar.markdown("""
    <div class="bn-nav-brand">
      <div class="bn-nav-mark">BN</div>
      <div class="bn-nav-copy">
        <strong>Beyond Numbers</strong>
        <small>INTELLIGENCE ÉCONOMIQUE · MAROC</small>
      </div>
    </div>
    """, unsafe_allow_html=True)


def go_to(page):
    st.session_state.main_navigation = page


def api(path, params=None, body=None, timeout=10):
    url = f"{BASE}/api/{path}"
    if params:
        url += "?" + urlencode(params, doseq=True)
    request = Request(url, data=json.dumps(body).encode() if body is not None else None,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            payload = json.load(error)
        except (ValueError, OSError):
            payload = None
        detail = payload.get("detail") if isinstance(payload, dict) else None
        st.error(detail if isinstance(detail, str) else f"La requête a échoué (HTTP {error.code}).")
    except (URLError, OSError, ValueError):
        st.error("Connexion à l’API impossible. Vérifiez que FastAPI et PostgreSQL sont démarrés.")
    st.stop()


def safe_api(path, params=None, body=None, timeout=10):
    """Appel non bloquant : renvoie None au lieu d’arrêter la page si l’API échoue."""
    url = f"{BASE}/api/{path}"
    if params:
        url += "?" + urlencode(params, doseq=True)
    request = Request(url, data=json.dumps(body).encode() if body is not None else None,
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except Exception:  # noqa: BLE001 - une section optionnelle ne doit jamais casser la page
        return None


def entities(dimension):
    return {row["code"]: row["label"] for row in api("regions" if dimension == "region" else "sectors")}


def period_label(period, grain):
    if grain == "year":
        return period[:4]
    if grain == "quarter":
        return f"T{(int(period[5:7]) - 1) // 3 + 1} {period[:4]}"
    return period[:7]


def format_number(value):
    return f"{float(value):,.2f}".rstrip("0").rstrip(".").replace(",", " ").replace(".", ",")


def select_slice(rows):
    filter_one, filter_two = st.columns(2)
    dimensions = list(dict.fromkeys(row["dimension"] for row in rows))
    dimension = filter_one.selectbox("Ventilation", dimensions, format_func=LABELS.get)
    selected = [row for row in rows if row["dimension"] == dimension]
    grains = list(dict.fromkeys(row["grain"] for row in selected))
    grain = filter_two.selectbox("Fréquence", grains, format_func=FREQUENCIES.get)
    return dimension, grain, [row for row in selected if row["grain"] == grain]


def source(row):
    st.markdown(f"**{row['producer']}** · {row['license']} · Qualité {row['quality_status']}")
    st.markdown(f"[Fiche officielle sur data.gov.ma]({row['catalog_url']}) · [Ressource]({row['resource_url']})")
    st.caption(f"Version {row['dataset_version_id']} · Acquisition {row['retrieved_at'][:10]}")


def observation_table(rows):
    observed = pd.DataFrame([{
        "Catégorie": row["entity_label"], "Période": period_label(row["starts_on"], row["grain"]),
        "Valeur": float(row["value"]) if row["value"] is not None else None, "Unité": row["unit"],
        "Statut": {"observed": "Observée", "missing": "Manquante", "suppressed": "Masquée"}.get(row["status"], row["status"]),
        "Cellule": row["source_locator"], "Version": row["dataset_version_id"],
        "Ressource": row["resource_url"],
    } for row in rows])
    return observed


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
                chart = alt.Chart(published).mark_bar(color=TEAL, cornerRadiusEnd=4).encode(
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
                chart = alt.Chart(published).mark_bar(color=ORANGE).encode(
                    x=alt.X("Valeur:Q", bin=alt.Bin(maxbins=8), title=observations[0]["unit"]),
                    y=alt.Y("count():Q", title="Nombre de catégories"),
                    tooltip=[alt.Tooltip("count():Q", title="Catégories")],
                ).properties(height=320)
                st.altair_chart(chart, width="stretch")
                st.caption("Chaque barre regroupe les catégories dont la valeur observée tombe dans l’intervalle indiqué.")

            shown = [row for row in observations if row.get("status") == "observed" and row.get("value") is not None]
            with st.container(border=True):
                if len(shown) > 30:
                    st.markdown('<div class="bn-panel-title">Expliquer ce graphe</div>', unsafe_allow_html=True)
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


def financial_simulator():
    page_header("Prévoir", "Simulateur financier",
                "Construisez une simulation à partir de vos hypothèses. Les résultats ne sont pas des prévisions ni un conseil financier.")
    st.caption("La base externe actuelle contient uniquement les effectifs CNSS 2022. Elle ne fournit aucun prix ou coût de projet. Les chiffres ci-dessous sont saisis par vous.")
    with st.expander("Hypothèses du projet", expanded=True):
        left, middle, right = st.columns(3)
        investment = left.number_input("Investissement initial (MAD)", min_value=0.0, value=50000.0, step=1000.0)
        sale_price = middle.number_input("Prix de vente unitaire (MAD)", min_value=0.0, value=100.0, step=5.0)
        monthly_units = right.number_input("Ventes par mois (unités)", min_value=0.0, value=100.0, step=10.0)
        fixed_costs = left.number_input("Coûts fixes mensuels (MAD)", min_value=0.0, value=5000.0, step=500.0)
        variable_cost = middle.number_input("Coût variable par unité (MAD)", min_value=0.0, value=40.0, step=5.0)
        additional = right.number_input("Autres charges mensuelles (MAD)", min_value=0.0, value=0.0, step=250.0)
        working_capital = left.number_input("Fonds de roulement initial (MAD)", min_value=0.0, value=10000.0, step=1000.0)
        contribution = middle.number_input("Apport personnel (MAD)", min_value=0.0, value=60000.0, step=1000.0)
        horizon = right.number_input("Horizon (mois)", min_value=1, max_value=60, value=12)
    with st.expander("Financement par emprunt"):
        c1, c2, c3 = st.columns(3)
        loan = c1.number_input("Montant du prêt (MAD)", min_value=0.0, value=0.0, step=1000.0)
        rate = c2.number_input("Taux annuel saisi (%)", min_value=0.0, max_value=100.0, value=0.0, step=0.25)
        term = c3.number_input("Durée du prêt (mois)", min_value=0, max_value=360, value=0)
    st.subheader("Réglages des scénarios")
    scenario_defaults = {
        "Défavorable": ("unfavorable", (0.8, 0.95, 1.1, 1.1)),
        "Central": ("central", (1.0, 1.0, 1.0, 1.0)),
        "Favorable": ("favorable", (1.2, 1.05, 0.95, 0.95)),
    }
    scenarios = {}
    for label, (key, defaults) in scenario_defaults.items():
        with st.expander(label, expanded=(label == "Central")):
            cols = st.columns(4)
            names = ("Volume", "Prix", "Coûts variables", "Coûts fixes")
            factors = [cols[i].number_input(f"{names[i]} ×", min_value=0.0, max_value=5.0, value=defaults[i], step=0.05, key=f"finance-{key}-{i}") for i in range(4)]
            scenarios[key] = dict(zip(("volume", "price", "variable_cost", "fixed_cost"), factors))
    payload = {
        "assumptions": {
            "initial_investment": investment, "sale_price": sale_price, "monthly_units": monthly_units,
            "fixed_costs": fixed_costs, "variable_cost_per_unit": variable_cost,
            "additional_monthly_costs": additional, "initial_working_capital": working_capital,
            "owner_contribution": contribution, "loan_principal": loan,
            "annual_interest_rate_pct": rate, "loan_term_months": term, "horizon_months": horizon,
        },
        "scenarios": scenarios,
    }
    with st.spinner("Calcul de la simulation."):
        validation = api("finance/validate", body=payload["assumptions"])
        for warning in validation["warnings"]:
            st.warning(warning)
        results = api("finance/simulate", body=payload)["results"]
        sensitivity_result = api("finance/sensitivity", body=payload)
    st.subheader("Résultats comparés")
    labels = {"unfavorable": "Défavorable", "central": "Central", "favorable": "Favorable"}
    summary = pd.DataFrame([{
        "Scénario": labels[name], "Chiffre d'affaires (MAD)": float(result["revenue_total"]),
        "Résultat avant impôt (MAD)": float(result["result_before_tax_total"]),
        "Seuil de rentabilité (unités/mois)": float(result["break_even_units"]) if result["break_even_units"] is not None else None,
        "Trésorerie finale (MAD)": float(result["ending_cash"]),
        "Récupération (mois)": float(result["payback_month"]) if result["payback_month"] is not None else None,
        "ROI (%)": float(result["roi_pct"]) if result["roi_pct"] is not None else None,
    } for name, result in results.items()])
    st.dataframe(summary, hide_index=True, width="stretch")
    st.caption("Aucun délai de récupération n'est affiché si le capital engagé n'est pas récupéré pendant l'horizon simulé. ROI = (résultat cumulé avant impôt − investissement et fonds de roulement) / capital engagé.")
    central = results["central"]
    cash_data = pd.DataFrame([{"Mois": "M0", "Trésorerie cumulée (MAD)": float(central["initial_cash_position"])}] + [
        {"Mois": f"M{row['month']}", "Trésorerie cumulée (MAD)": float(row["cumulative_cash"])} for row in central["monthly"]
    ]).set_index("Mois")
    st.subheader("Trésorerie du scénario central")
    st.line_chart(cash_data, y_label="MAD")
    st.subheader("Analyse de sensibilité du scénario central")
    st.caption(f"Variation unitaire de ±{sensitivity_result['perturbation_pct']} %. Classement indicatif selon la variation relative combinée des résultats, de la trésorerie, du seuil et du ROI.")
    impacts = pd.DataFrame(sensitivity_result["impacts"])
    st.dataframe(impacts, hide_index=True, width="stretch")
    st.write("Paramètres les plus influents dans cette simulation : " + ", ".join(sensitivity_result["most_influential"][:3]))
    with st.expander("Formules et limites"):
        st.markdown("""
        - Chiffre d'affaires = prix × volume mensuel.
        - Marge unitaire = prix − coût variable unitaire.
        - Résultat opérationnel simplifié = ventes − coûts variables − coûts fixes − autres charges mensuelles.
        - Seuil mensuel en unités = (coûts fixes + autres charges) / marge unitaire, uniquement si la marge unitaire est positive.
        - Trésorerie M0 = apport + prêt − investissement initial − fonds de roulement. Les ventes sont encaissées et les charges payées dans le même mois.
        - Les mensualités de prêt sont calculées selon une annuité constante. Le principal rembourse la dette; seuls les intérêts réduisent le résultat.
        - Les impôts, amortissements, TVA, inflation, délais clients/fournisseurs, saisonnalité et croissance ne sont pas modélisés.
        - Les scénarios sont déterministes et configurables. Ils ne représentent pas des probabilités ni des prévisions.
        """)


def assistant_page():
    if "assistant_session_id" not in st.session_state:
        st.session_state.assistant_session_id = str(uuid.uuid4())
    if "assistant_messages" not in st.session_state:
        st.session_state.assistant_messages = []

    title, actions = st.columns([5, 1.3], vertical_alignment="bottom")
    with title:
        page_header("Comprendre", "Assistant IA")
    if actions.button("Nouvelle conversation", key="assistant-new-conversation", width="stretch"):
        st.session_state.assistant_session_id = str(uuid.uuid4())
        st.session_state.assistant_messages = []
        st.rerun()

    st.write("Posez une question sur les données chargées, demandez une comparaison ou joignez des hypothèses pour une simulation.")
    status = api("assistant/status")
    st.caption(f"LLM : {status['llm_provider']} · {status['llm_model']} · "
               f"{'connecté' if status['llm_available'] else 'indisponible'} · "
               f"Index documentaire : {'prêt' if status['rag_index_available'] else 'absent'}")
    if not status["llm_available"]:
        st.info("Le service de génération est indisponible. Une réponse de repli déterministe sera utilisée quand un outil le permet.")
    if not status["rag_index_available"]:
        st.warning("L'index RAG n'est pas construit. Les réponses documentaires seront limitées.")
    use_finance = st.checkbox("Joindre des hypothèses au simulateur financier", value=False)
    simulation = None
    if use_finance:
        with st.expander("Hypothèses à transmettre à l'assistant", expanded=True):
            columns = st.columns(3)
            investment = columns[0].number_input("Investissement initial (MAD)", min_value=0.0, value=50000.0, key="assistant-investment")
            price = columns[1].number_input("Prix unitaire (MAD)", min_value=0.0, value=100.0, key="assistant-price")
            units = columns[2].number_input("Ventes mensuelles (unités)", min_value=0.0, value=100.0, key="assistant-units")
            fixed = columns[0].number_input("Coûts fixes mensuels (MAD)", min_value=0.0, value=5000.0, key="assistant-fixed")
            variable = columns[1].number_input("Coût variable unitaire (MAD)", min_value=0.0, value=40.0, key="assistant-variable")
            additional = columns[2].number_input("Autres charges mensuelles (MAD)", min_value=0.0, value=0.0, key="assistant-additional")
            capital = columns[0].number_input("Fonds de roulement initial (MAD)", min_value=0.0, value=10000.0, key="assistant-capital")
            contribution = columns[1].number_input("Apport personnel (MAD)", min_value=0.0, value=60000.0, key="assistant-contribution")
            horizon = columns[2].number_input("Horizon (mois)", min_value=1, max_value=60, value=12, key="assistant-horizon")
        simulation = {
            "assumptions": {"initial_investment": investment, "sale_price": price, "monthly_units": units,
                            "fixed_costs": fixed, "variable_cost_per_unit": variable,
                            "additional_monthly_costs": additional, "initial_working_capital": capital,
                            "owner_contribution": contribution, "horizon_months": horizon}
        }
    for message in st.session_state.assistant_messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("sources"):
                for index, item in enumerate(message["sources"], start=1):
                    st.markdown(f"[S{index}] [{item['label']}]({item['url']}) · "
                                f"[Ressource officielle]({item['resource_url']})")
                    if item.get("origin") == "dvc_official_snapshot":
                        st.caption("Snapshot DVC local — PostgreSQL indisponible")
                    details = " · ".join(str(value) for value in (item.get("period"), item.get("locator"), item.get("version")) if value)
                    if details:
                        st.caption(details)
            if message.get("warnings"):
                for warning in message["warnings"]:
                    st.caption("Limite : " + warning)
            if message.get("provider"):
                if message["provider"] == "fallback":
                    st.caption("Réponse de repli déterministe · le LLM n'a pas généré ce texte.")
                else:
                    detail = f"Réponse générée par {message['provider']} · {message.get('model', '')}"
                    if message.get("tool"):
                        detail += f" · outil : {message['tool']}"
                    st.caption(detail)
    prompt = st.chat_input("Posez une question économique ou poursuivez la conversation…")
    if prompt:
        history = [{"role": item["role"], "content": item["content"]} for item in st.session_state.assistant_messages[-12:]]
        st.session_state.assistant_messages.append({"role": "user", "content": prompt})
        with st.spinner("Recherche des données et préparation de la réponse."):
            response = api("assistant/chat", timeout=60, body={"session_id": st.session_state.assistant_session_id,
                                                   "message": prompt, "history": history,
                                                   "simulation": simulation})
        st.session_state.assistant_messages.append({"role": "assistant", "content": response["answer"],
                                                    "sources": response["sources"], "warnings": response["warnings"],
                                                    "provider": response["provider"], "model": response["model"],
                                                    "tool": response.get("tool")})
        st.rerun()
    with st.expander("Périmètre et limites"):
        st.markdown("""
        - Les données économiques externes et les connaissances documentaires viennent exclusivement de data.gov.ma.
        - Le LLM rédige à partir de résultats et de passages fournis par les outils; les requêtes SQL et les calculs lui sont interdits.
        - Les comparaisons sont descriptives et ne mesurent pas la rentabilité d'un projet.
        - Les simulations sont déterministes et reposent sur les hypothèses saisies par l'utilisateur.
        - La projection du chômage est expérimentale et toujours affichée avec sa marge d'erreur habituelle.
        - L'historique est conservé en mémoire de session Streamlit et côté API en mémoire de processus, sans stockage durable.
        """)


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


def quarter_label(value):
    return f"T{(value.month - 1) // 3 + 1} {value.year}"


def fmt3(value):
    return f"{float(value):.3f}".replace(".", ",")


def leaderboard_html(results, key, scale_max):
    rows = sorted(results, key=lambda item: key(item))
    shades = [TEAL, "#6fa4a7", TEAL_SOFT, "#cfe0e0"]
    html = []
    for index, result in enumerate(rows):
        value = float(key(result))
        width = max(6, min(100, 100 * value / scale_max)) if scale_max else 0
        html.append(
            f'<div><div class="bn-bar-row"><span>{MODEL_LABELS.get(result["model"], result["model"])}</span>'
            f'<span>{fmt3(value)}</span></div>'
            f'<div class="bn-bar" style="width:{width:.0f}%;background:{shades[min(index, 3)]}"></div></div>'
        )
    return '<div class="bn-bars">' + "".join(html) + "</div>"


FOCUS_LABELS = {"auto": "Lecture générale", "tendance": "Tendance", "comparaison": "Écarts entre séries",
                "rupture": "Ruptures et pics"}


def explain_chart_panel(key, title, series, start=None, end=None, mode="series"):
    """Bouton « Expliquer ce graphe » : envoie l’identité des séries (pas les valeurs) au backend,
    qui relit Gold, calcule les statistiques et fait rédiger le LLM sous contrôle des chiffres."""
    request = {"title": title, "series": series, "start": start, "end": end, "mode": mode}
    fingerprint = json.dumps(request, sort_keys=True, ensure_ascii=False, default=str)
    state_key = f"explain-chart-{key}"
    stored = st.session_state.get(state_key)
    if stored and stored.get("fingerprint") != fingerprint:
        stored = None
        st.session_state.pop(state_key, None)
    st.markdown('<div class="bn-panel-title">Expliquer ce graphe</div>', unsafe_allow_html=True)
    st.caption("Le backend relit les séries affichées dans Gold, calcule les statistiques, puis le LLM "
               "rédige. Tout chiffre absent des données fait rejeter le texte.")
    focus_slot, button_slot = st.columns([1.4, 1], vertical_alignment="bottom")
    focus = focus_slot.selectbox("Angle", list(FOCUS_LABELS), format_func=FOCUS_LABELS.get,
                                 key=f"{state_key}-focus")
    if button_slot.button("Expliquer ce graphe", key=f"{state_key}-button", type="primary", width="stretch"):
        with st.spinner("Lecture des séries et rédaction de l’explication…"):
            result = safe_api("assistant/explain-chart", body={**request, "focus": focus}, timeout=60)
        if result is None:
            st.warning("L’explication est indisponible pour le moment (API ou LLM injoignable).")
            return
        stored = {"fingerprint": fingerprint, "result": result}
        st.session_state[state_key] = stored
    if not stored:
        return
    result = stored["result"]
    st.markdown(result["answer"])
    rows = []
    snapshot = result.get("snapshot")
    if snapshot:
        rows = [{"Catégorie": item["label"], "Valeur": format_number(item["value"])} for item in snapshot["ranking"]]
    for item in ([] if snapshot else result.get("stats", [])):
        if not item.get("first"):
            continue
        change = item.get("change_over_window") or {}
        rows.append({"Série": item["label"], "Début": format_number(item["first"]["value"]),
                     "Fin": format_number(item["last"]["value"]),
                     "Écart": format_number(change["absolute_change"]) if change.get("absolute_change") is not None else "—",
                     "Var. %": format_number(change["relative_change_pct"]) if change.get("relative_change_pct") is not None else "—",
                     "Min": format_number(item["minimum"]["value"]), "Max": format_number(item["maximum"]["value"]),
                     "Points": item["points"]["value"]})
    if rows:
        with st.expander("Chiffres transmis au LLM"):
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            for pair in result.get("pairs", []):
                corr = pair.get("correlation_levels")
                if corr:
                    st.caption(f"Corrélation {pair['series'][0]} / {pair['series'][1]} : {format_number(corr['value'])} "
                               f"sur {pair['common_points']['value']} points ({pair['alignment']}).")
    for item in result.get("sources", []):
        st.markdown(f"[Source : {item['label']}]({item['url']})")
    for warning in result.get("warnings", []):
        st.caption("Limite : " + warning)
    if result.get("provider") in {"deterministic", "deterministic_fallback"}:
        st.caption("Résumé déterministe · le LLM n’a pas rédigé ce texte.")
    else:
        st.caption(f"Rédigé par {result.get('provider')} · {result.get('model', '')} · chiffres vérifiés contre Gold.")


def unemployment_page():
    page_header("Prévoir", "Chômage & prévision",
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
                     f"{quarter_label(forecast_period)} · baseline naïve", accent=True)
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
            st.markdown('<div class="bn-panel-title">'
                        + ("Évolution des taux sélectionnés" if comparison_mode else "Historique et prévision")
                        + "</div>", unsafe_allow_html=True)
            line_series_ok = (
                frame.groupby(comparison_dimension)["starts_on"].nunique()
                .eq(frame.groupby(comparison_dimension).size()).all()
                if comparison_mode else frame["starts_on"].is_unique
            )
            x_axis = alt.X("starts_on:T", title=None, scale=alt.Scale(padding=16), axis=alt.Axis(
                format="%Y", grid=False, labelColor=MUTED, domainColor=LINE))
            y_axis = alt.Y("value:Q", title=display_unit, scale=alt.Scale(zero=False), axis=alt.Axis(
                gridColor="#e8eeec", labelColor=MUTED, titleColor=MUTED))
            period_tip = alt.Tooltip("starts_on:T", title="Période", format="%b %Y")
            value_tip = alt.Tooltip("value:Q", title=display_unit, format=",.2f")
            if line_series_ok and comparison_mode:
                base_chart = alt.Chart(frame).encode(
                    x=x_axis, y=y_axis,
                    color=alt.Color(f"{comparison_dimension}:N", title=None,
                                    scale=alt.Scale(range=SERIES_COLORS), legend=alt.Legend(orient="top")),
                    tooltip=[alt.Tooltip(f"{comparison_dimension}:N", title="Série"), period_tip, value_tip],
                )
                chart = base_chart.mark_line(strokeWidth=2.4) + base_chart.mark_point(filled=True, size=26)
            elif line_series_ok:
                observed = frame.assign(Série="Observé")
                base_chart = alt.Chart(observed).encode(x=x_axis, y=y_axis, tooltip=[period_tip, value_tip])
                layers = [
                    base_chart.mark_line(color=INK, strokeWidth=2.4),
                ]
                if benchmark and benchmark.get("validation"):
                    try:
                        start_year = int(str(benchmark["validation"])[:4])
                        band = pd.DataFrame([{"start": pd.Timestamp(year=start_year, month=1, day=1),
                                              "end": frame["starts_on"].max()}])
                        layers.insert(0, alt.Chart(band).mark_rect(color="#eef3f2").encode(x="start:T", x2="end:T"))
                    except ValueError:
                        pass
                if forecast:
                    forecast_frame = pd.DataFrame([
                        {"starts_on": latest["starts_on"], "value": float(latest["value"])},
                        {"starts_on": pd.to_datetime(forecast["forecast_quarter"]),
                         "value": float(forecast["forecast_rate_pct"])},
                    ])
                    layers.append(alt.Chart(forecast_frame).mark_line(
                        color=ORANGE, strokeWidth=2.4, strokeDash=[5, 4]).encode(x="starts_on:T", y="value:Q"))
                    layers.append(alt.Chart(forecast_frame.tail(1)).mark_point(
                        color=ORANGE, filled=True, size=80, opacity=1).encode(
                        x="starts_on:T", y="value:Q", tooltip=[period_tip, value_tip]))
                chart = alt.layer(*layers)
            else:
                st.info("Certaines périodes se répètent dans une même série ; elles restent affichées en points.")
                color = (alt.Color(f"{comparison_dimension}:N", title=None, scale=alt.Scale(range=SERIES_COLORS))
                         if comparison_mode else alt.value(TEAL))
                chart = alt.Chart(frame).mark_circle(size=60, opacity=0.85).encode(
                    x=x_axis, y=y_axis, color=color, tooltip=[period_tip, value_tip])
            st.altair_chart(chart.properties(height=340, background="#ffffff").interactive(), width="stretch")
            legend = "Observé" + (" · Prévision T+1 en pointillé orange" if forecast else "")
            if benchmark:
                legend += " · zone grisée : période de vérification de la projection"
            st.caption(f"{legend}. Source : HCP · {len(frame)} observations · {start_label} à {latest_label}")

    if model_column is not None:
        with model_column, st.container(border=True):
            if comparison_mode:
                st.markdown('<div class="bn-panel-title">Dernières valeurs publiées</div>', unsafe_allow_html=True)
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
                st.markdown('<div class="bn-panel-title">Fiabilité de la projection</div>', unsafe_allow_html=True)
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
            st.markdown('<div class="bn-panel-title">Observations et traçabilité</div>', unsafe_allow_html=True)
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


def projection_margin(results):
    """Marge d’erreur habituelle de la projection publiée (baseline naïve), en points."""
    naive = next((item for item in results or [] if item.get("model") == "naive"), None)
    if naive is None or naive.get("test", {}).get("mae") is None:
        return None
    return float(naive["test"]["mae"])


def projection_reliability(margin):
    if margin < 0.5:
        return "Bonne"
    if margin < 1:
        return "Moyenne"
    return "Faible"


def benchmark_period_label(period):
    """« 2023Q1–2025Q4 » → « T1 2023 – T4 2025 » (libellé lisible)."""
    parts = str(period).replace("\u2013", "-").split("-")
    labels = []
    for part in parts:
        part = part.strip()
        if len(part) == 6 and part[4] == "Q":
            labels.append(f"T{part[5]} {part[:4]}")
        elif part:
            labels.append(part)
    return " – ".join(labels) if labels else "la période de vérification"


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
                st.markdown('<div class="bn-panel-title">MAE par période (points)</div>', unsafe_allow_html=True)
                chart = alt.Chart(pd.DataFrame(long_rows)).mark_bar(cornerRadiusEnd=3).encode(
                    y=alt.Y("Modèle:N", title=None),
                    yOffset="Période:N",
                    x=alt.X("MAE:Q", title="MAE (points)"),
                    color=alt.Color("Période:N", title=None, sort=["Validation", "Diagnostic"],
                                    scale=alt.Scale(domain=["Validation", "Diagnostic"], range=[TEAL_SOFT, TEAL]),
                                    legend=alt.Legend(orient="top")),
                    tooltip=["Modèle", "Période", alt.Tooltip("MAE:Q", format=".3f")],
                ).properties(height=240)
                st.altair_chart(chart, width="stretch")
        with table_column:
            with st.container(border=True):
                st.markdown('<div class="bn-panel-title">Métriques détaillées</div>', unsafe_allow_html=True)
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
        ("Chômage & prévision", "Taux HCP et projection du trimestre suivant, avec sa marge d’erreur."),
        ("Observatoire", "Indicateurs par région et par secteur, avec leurs sources."),
        ("Assistant IA", "Questions en langage naturel, réponses sourcées."),
    ]
    for column, (target, text) in zip(st.columns(3, gap="medium"), shortcuts, strict=True):
        with column:
            with st.container(border=True):
                st.markdown(f'<div class="bn-panel-title">{target}</div>', unsafe_allow_html=True)
                st.caption(text)
                st.button("Ouvrir", key=f"overview-open-{target}", on_click=go_to, args=(target,))

    if not domains.empty and {"domain", "observations"} <= set(domains.columns):
        with st.container(border=True):
            st.markdown('<div class="bn-panel-title">Couverture des données Gold par domaine</div>', unsafe_allow_html=True)
            chart = alt.Chart(domains).mark_bar(color=TEAL, cornerRadiusEnd=3).encode(
                x=alt.X("observations:Q", title="Observations", axis=alt.Axis(format="~s", tickCount=6)),
                y=alt.Y("domain:N", sort="-x", title=None),
                tooltip=list(domains.columns),
            ).properties(height=max(200, 26 * len(domains)))
            st.altair_chart(chart, width="stretch")
            with st.expander("Tableau des domaines"):
                st.dataframe(domains, hide_index=True, width="stretch")
    st.caption("Données historiques issues des ressources publiées sur data.gov.ma.")


def sources_page(catalog):
    page_header("Comprendre", "Sources & méthodologie",
                "Définitions, couverture et provenance de chaque indicateur de l’Observatoire.")
    for row in catalog:
        with st.container(border=True):
            st.markdown(f'<div class="bn-panel-title">{row["label"]} · {LABELS[row["dimension"]]}</div>',
                        unsafe_allow_html=True)
            st.write(row["definition"])
            st.caption(f"{row['unit']} · {FREQUENCIES[row['grain']]} · {', '.join(period_label(p, row['grain']) for p in row['periods'])}")
            source(row)
            with st.expander("Provenance détaillée"):
                st.json({key: row[key] for key in ("dataset_id", "source_resource_id", "sha256", "transform_version")})
    st.write("Les variations exigent une série cohérente. Le score Min–Max pondéré exige deux indicateurs communs à poids positif. "
             "La sensibilité modifie chaque poids de ±20 % à tour de rôle.")


def main():
    st.set_page_config(page_title="Beyond Numbers", layout="wide")
    apply_theme()
    render_sidebar_brand()
    requested_page = st.query_params.get("page")
    requested_page = LEGACY_PAGES.get(requested_page, requested_page)
    if "main_navigation" not in st.session_state:
        st.session_state.main_navigation = requested_page if requested_page in PAGES else PAGES[0]
    page = st.sidebar.radio("Navigation", PAGES, key="main_navigation", label_visibility="collapsed")
    render_sidebar_status()
    if st.query_params.get("page") == INTERNAL_MODELS_PAGE:
        models_page()
        return

    if page == "Mon parcours":
        journey.journey_page(api, safe_api, page_header)
    elif page == "Vue d’ensemble":
        overview_page()
    elif page == "Chômage & prévision":
        unemployment_page()
    elif page == "Simulateur financier":
        financial_simulator()
    elif page == "Assistant IA":
        assistant_page()
    elif page == "Observatoire":
        observatory()
    else:
        with st.spinner("Lecture du catalogue…"):
            catalog = api("indicators")
        if not catalog:
            st.info("Aucun indicateur disponible dans le catalogue de l’Observatoire.")
            return
        if page == "Comparateur":
            comparator(catalog)
        else:
            sources_page(catalog)


if __name__ == "__main__":
    main()
