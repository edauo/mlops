"""Composants visuels partagés : thème, en-têtes, cartes KPI, cartes d'enseignement, graphiques.

Toutes les couleurs et tailles viennent de ``frontend.design.tokens``.
"""

from __future__ import annotations

import html
from contextlib import contextmanager

import altair as alt
import streamlit as st

from frontend.design import tokens as t
from frontend.design.tokens import px


def _css() -> str:
    return f"""
    <style>
    :root {{ color-scheme: light; --bn-ink: {t.INK}; --bn-muted: {t.MUTED}; --bn-accent: {t.ACCENT};
             --bn-line: {t.LINE}; --bn-surface: {t.SURFACE}; }}
    [data-testid="stAppViewContainer"] {{ background: {t.CANVAS}; color: var(--bn-ink); }}
    [data-testid="stHeader"] {{ background: {t.HEADER_GLASS}; }}
    [data-testid="stMainBlockContainer"], .block-container {{ padding-top: {px(t.SPACE_6)}; max-width: 1320px; }}
    h1, h2, h3, h4 {{ color: var(--bn-ink); letter-spacing: -.02em; }}
    [data-testid="stHeading"] h2 {{ font-size: {px(t.FONT_XL)}; font-weight: 700; padding: {px(t.SPACE_1)} 0 0; }}
    [data-testid="stHeading"] h3 {{ font-size: {px(t.FONT_LG)}; font-weight: 650; }}
    [data-testid="stCaptionContainer"], .stCaption {{ font-size: {px(t.FONT_SM)}; color: var(--bn-muted); }}

    [data-testid="stMetric"] {{ background: var(--bn-surface); border: 1px solid var(--bn-line);
      border-radius: {px(t.RADIUS_MD)}; padding: {px(t.SPACE_3)} {px(t.SPACE_4)}; }}
    [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {{ color: var(--bn-muted) !important; font-size: {px(t.FONT_SM)}; }}
    [data-testid="stMetricValue"] {{ color: var(--bn-ink); font-weight: 700; font-size: {px(t.FONT_XL)}; }}

    [data-testid="stVerticalBlockBorderWrapper"] {{ background: var(--bn-surface); border-color: var(--bn-line) !important;
      border-radius: {px(t.RADIUS_LG)}; }}
    [data-testid="stExpander"] {{ background: var(--bn-surface); border: 1px solid var(--bn-line); border-radius: {px(t.RADIUS_MD)}; }}
    [data-testid="stDataFrame"], [data-testid="stTable"] {{ border: 1px solid var(--bn-line); border-radius: {px(t.RADIUS_MD)}; overflow: hidden; }}
    [data-testid="stAlert"] {{ border-radius: {px(t.RADIUS_MD)}; }}
    [data-testid="stTabs"] button[aria-selected="true"] {{ color: var(--bn-accent); }}

    .stButton > button {{ min-height: 42px; border: 1px solid var(--bn-accent); border-radius: {px(t.RADIUS_SM)};
      background: var(--bn-accent); color: {t.SURFACE}; font-weight: 600; transition: background .15s ease; }}
    .stButton > button:hover {{ background: {t.ACCENT_STRONG}; border-color: {t.ACCENT_STRONG}; color: {t.SURFACE}; }}
    .stButton > button:focus-visible {{ outline: 3px solid {t.ACCENT_RING}; outline-offset: 2px; }}

    [data-testid="stWidgetLabel"] p {{ color: var(--bn-ink) !important; font-weight: 500; font-size: {px(t.FONT_SM)}; }}
    [data-baseweb="select"] > div, [data-baseweb="input"] > div {{ background: var(--bn-surface) !important;
      border-color: {t.FIELD_BORDER} !important; border-radius: {px(t.RADIUS_SM)} !important; }}
    [data-baseweb="tag"], [data-tag] {{ background: {t.ACCENT_SOFT} !important; color: var(--bn-ink) !important; border: 1px solid {t.FIELD_BORDER}; }}
    [data-baseweb="tag"] *, [data-tag] * {{ color: var(--bn-ink) !important; fill: var(--bn-ink) !important; }}
    [data-testid="stButtonGroup"] button[kind$="Active"], [data-testid="stButtonGroup"] button[aria-checked="true"] {{
      background: {t.ACCENT_SOFT} !important; border-color: var(--bn-accent) !important; color: var(--bn-ink) !important; }}
    [data-testid="stButtonGroup"] button p {{ color: inherit !important; }}
    [data-testid="stCheckbox"] [data-baseweb="checkbox"] > span:first-child {{ border-color: var(--bn-accent) !important; }}
    [data-testid="stSlider"] [role="slider"] {{ background: var(--bn-accent) !important; }}
    [data-baseweb="select"] > div:focus-within, [data-baseweb="input"] > div:focus-within {{ border-color: var(--bn-accent) !important; }}

    .bn-kicker {{ color: var(--bn-accent); font-size: {px(t.FONT_XS)}; font-weight: 700; letter-spacing: .1em;
      text-transform: uppercase; margin: {px(t.SPACE_2)} 0 -{px(t.SPACE_2)}; }}
    .bn-panel-title {{ color: var(--bn-ink); font-size: {px(t.FONT_MD)}; font-weight: 650; margin-bottom: {px(t.SPACE_2)}; }}
    .bn-kpi {{ background: var(--bn-surface); border: 1px solid var(--bn-line); border-radius: {px(t.RADIUS_MD)};
      padding: {px(t.SPACE_3)} {px(t.SPACE_4)}; margin-bottom: {px(t.SPACE_2)}; box-sizing: border-box; }}
    .bn-kpi__label {{ color: var(--bn-muted); font-size: {px(t.FONT_SM)}; }}
    .bn-kpi__value {{ color: var(--bn-ink); font-size: {px(t.FONT_XL)}; font-weight: 700; margin-top: {px(t.SPACE_1)}; line-height: 1.2; }}
    .bn-kpi__value.is-accent {{ color: var(--bn-accent); }}
    .bn-kpi__sub {{ color: var(--bn-muted); font-size: {px(t.FONT_XS)}; margin-top: {px(t.SPACE_1)}; }}
    .bn-kpi__delta {{ display: inline-block; font-size: {px(t.FONT_XS)}; font-weight: 600; border-radius: {px(t.RADIUS_SM)};
      padding: 1px {px(t.SPACE_2)}; margin-left: {px(t.SPACE_2)}; vertical-align: middle; }}
    .bn-kpi__delta.is-bad {{ background: {t.BAD_SOFT}; color: {t.BAD}; }}
    .bn-kpi__delta.is-good {{ background: {t.GOOD_SOFT}; color: {t.GOOD}; }}
    .bn-kpi__delta.is-neutral {{ background: {t.SUBTLE}; color: var(--bn-muted); }}
    .bn-insight {{ border-left: 3px solid var(--bn-accent); background: var(--bn-surface); border-radius: {px(t.RADIUS_SM)};
      padding: {px(t.SPACE_3)} {px(t.SPACE_4)}; margin-bottom: {px(t.SPACE_3)}; border-top: 1px solid var(--bn-line);
      border-right: 1px solid var(--bn-line); border-bottom: 1px solid var(--bn-line); }}
    .bn-insight__figure {{ color: var(--bn-ink); font-size: {px(t.FONT_LG)}; font-weight: 700; }}
    .bn-insight__text {{ color: var(--bn-ink); font-size: {px(t.FONT_SM)}; line-height: 1.5; margin-top: {px(t.SPACE_1)}; }}
    .bn-insight__source {{ color: var(--bn-muted); font-size: {px(t.FONT_XS)}; margin-top: {px(t.SPACE_2)}; }}
    .bn-badge {{ display: inline-block; background: {t.SUBTLE}; color: var(--bn-muted); border: 1px solid var(--bn-line);
      border-radius: {px(t.RADIUS_SM)}; padding: 2px {px(t.SPACE_2)}; font-size: {px(t.FONT_XS)}; margin: 0 {px(t.SPACE_1)} {px(t.SPACE_1)} 0; }}
    .bn-badge a {{ color: var(--bn-accent); text-decoration: none; }}
    .bn-note {{ background: {t.WARN_SOFT}; color: {t.WARN_INK}; border-radius: {px(t.RADIUS_SM)};
      padding: {px(t.SPACE_2)} {px(t.SPACE_3)}; font-size: {px(t.FONT_SM)}; line-height: 1.45; margin: {px(t.SPACE_2)} 0; }}
    .bn-tile__name {{ color: var(--bn-ink); font-size: {px(t.FONT_MD)}; font-weight: 650; }}
    .bn-tile__question {{ color: var(--bn-muted); font-size: {px(t.FONT_SM)}; min-height: 42px; margin: {px(t.SPACE_1)} 0 {px(t.SPACE_2)}; }}
    .bn-tile__status {{ font-size: {px(t.FONT_XS)}; font-weight: 600; }}
    .bn-tile__status.is-ready {{ color: {t.GOOD}; }}
    .bn-tile__status.is-pending {{ color: {t.WARN}; }}

    [data-testid="stSidebar"] {{ background: var(--bn-surface) !important; border-right: 1px solid var(--bn-line); }}
    [data-testid="stSidebarNav"] a {{ border-radius: {px(t.RADIUS_SM)}; }}
    [data-testid="stSidebarNav"] a[aria-current="page"] {{ background: {t.ACCENT_SOFT}; }}
    [data-testid="stNavSectionHeader"] {{ font-size: {px(t.FONT_XS)} !important; letter-spacing: .1em; }}
    .bn-nav-brand {{ display: flex; align-items: center; gap: {px(t.SPACE_3)}; margin: 0 {px(t.SPACE_1)} {px(t.SPACE_3)};
      padding-bottom: {px(t.SPACE_3)}; border-bottom: 1px solid var(--bn-line); }}
    .bn-nav-mark {{ display: grid; place-items: center; width: 36px; height: 36px; flex: 0 0 36px; border-radius: {px(t.RADIUS_SM)};
      background: var(--bn-ink); color: {t.SURFACE}; font-size: {px(t.FONT_XS)}; font-weight: 700; }}
    .bn-nav-copy {{ display: flex; flex-direction: column; gap: 2px; }}
    .bn-nav-copy strong {{ color: var(--bn-ink); font-size: {px(t.FONT_MD)}; }}
    .bn-nav-copy small {{ color: var(--bn-muted); font-size: {px(t.FONT_XS)}; font-weight: 600; letter-spacing: .04em; }}
    .bn-status {{ margin-top: {px(t.SPACE_5)}; padding: {px(t.SPACE_2)} {px(t.SPACE_3)}; border-radius: {px(t.RADIUS_SM)};
      background: {t.SUBTLE}; font-size: {px(t.FONT_XS)}; color: {t.NAV_TEXT}; display: flex; flex-direction: column; gap: {px(t.SPACE_1)}; }}
    .bn-dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: {px(t.SPACE_2)}; }}
    </style>
    """


def apply_theme() -> None:
    """Thème « Cockpit clair », appliqué une fois par l'entrée de l'application."""
    st.markdown(_css(), unsafe_allow_html=True)
    alt.theme.enable("beyond_numbers")


@alt.theme.register("beyond_numbers", enable=False)
def _altair_theme() -> alt.theme.ThemeConfig:
    axis = {"labelColor": t.MUTED, "titleColor": t.MUTED, "domainColor": t.LINE, "tickColor": t.LINE,
            "gridColor": t.GRID, "labelFontSize": t.FONT_XS, "titleFontSize": t.FONT_XS}
    return {"config": {
        "background": t.SURFACE, "view": {"stroke": None},
        "axis": axis, "legend": {"labelColor": t.INK, "titleColor": t.MUTED, "labelFontSize": t.FONT_XS,
                                 "titleFontSize": t.FONT_XS},
        "range": {"category": t.CATEGORICAL, "ramp": t.SEQUENTIAL, "diverging": t.DIVERGING},
        "line": {"strokeWidth": 2}, "bar": {"cornerRadiusEnd": 4},
    }}


def page_header(kicker: str, title: str, description: str | None = None) -> None:
    st.markdown(f'<div class="bn-kicker">{html.escape(kicker)}</div>', unsafe_allow_html=True)
    st.header(title, anchor=False)
    if description:
        st.caption(description)


def panel_title(text: str, slot=None) -> None:
    (slot or st).markdown(f'<div class="bn-panel-title">{html.escape(text)}</div>', unsafe_allow_html=True)


def delta_tone(change: float | None, direction: str | None) -> str:
    """« good », « bad » ou « neutral » selon le sens souhaitable de l'indicateur.

    ``direction`` vaut ``higher_is_better``, ``higher_is_worse`` ou ``neutral``.
    """
    if not change or direction not in {"higher_is_better", "higher_is_worse"}:
        return "neutral"
    rising = change > 0
    return "good" if rising == (direction == "higher_is_better") else "bad"


def kpi_card(slot, label, value, sub=None, delta=None, accent=False, direction="higher_is_worse") -> None:
    """Carte KPI : libellé, valeur, variation ▲/▼ colorée selon le sens de l'indicateur.

    ``delta`` est un couple ``(variation numérique, texte affiché)``. La flèche suit le signe ;
    la couleur suit ``direction`` (une hausse du chômage est défavorable, une hausse du PIB favorable).
    """
    delta_html = ""
    if delta is not None:
        change, text = delta
        arrow = "▲" if change and change > 0 else ("▼" if change and change < 0 else "■")
        tone = delta_tone(change, direction)
        label_text = {"good": "évolution favorable", "bad": "évolution défavorable"}.get(tone, "variation")
        delta_html = (f'<span class="bn-kpi__delta is-{tone}" title="{label_text}" aria-label="{label_text}">'
                      f'{arrow} {html.escape(str(text))}</span>')
    sub_html = f'<div class="bn-kpi__sub">{html.escape(str(sub))}</div>' if sub else ""
    slot.markdown(
        f'<div class="bn-kpi"><div class="bn-kpi__label">{html.escape(str(label))}</div>'
        f'<div class="bn-kpi__value{" is-accent" if accent else ""}">{html.escape(str(value))}{delta_html}</div>'
        f"{sub_html}</div>",
        unsafe_allow_html=True,
    )


def source_badge(label: str, url: str | None = None, slot=None) -> None:
    text = html.escape(label)
    if url and url.startswith("https://"):
        text = f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener">{text}</a>'
    (slot or st).markdown(f'<span class="bn-badge">Source · {text}</span>', unsafe_allow_html=True)


def insight_card(text: str, figure: str | None = None, source: str | None = None, slot=None) -> None:
    """Un enseignement : un chiffre, une phrase, sa source."""
    figure_html = f'<div class="bn-insight__figure">{html.escape(figure)}</div>' if figure else ""
    source_html = f'<div class="bn-insight__source">Source · {html.escape(source)}</div>' if source else ""
    (slot or st).markdown(
        f'<div class="bn-insight">{figure_html}<div class="bn-insight__text">{html.escape(text)}</div>'
        f"{source_html}</div>", unsafe_allow_html=True)


def caveat_note(text: str, slot=None) -> None:
    (slot or st).markdown(f'<div class="bn-note">{html.escape(text)}</div>', unsafe_allow_html=True)


@contextmanager
def chart_card(title: str, caption: str | None = None):
    """Cadre d'un graphique : titre (la question), contenu, puis légende sous le graphique."""
    with st.container(border=True):
        panel_title(title)
        yield
        if caption:
            st.caption(caption)


def sector_tile(sector: dict, key: str) -> bool:
    """Tuile d'un secteur. Renvoie True si l'utilisateur l'ouvre."""
    ready = sector.get("status") == "disponible"
    with st.container(border=True):
        st.markdown(
            f'<div class="bn-tile__name">{html.escape(sector["label"])}</div>'
            f'<div class="bn-tile__question">{html.escape(sector.get("question", ""))}</div>'
            f'<div class="bn-tile__status {"is-ready" if ready else "is-pending"}">'
            f'{"● Données certifiées" if ready else "○ En préparation"}</div>',
            unsafe_allow_html=True)
        return st.button("Explorer" if ready else "Voir le périmètre", key=key, width="stretch")


def status_lines(lines: list[tuple[str, str]], slot=None) -> None:
    """Pastilles d'état (« ok », « warn », « down ») de la barre latérale."""
    items = "".join(f'<span><span class="bn-dot" style="background:{t.STATUS[state]}"></span>{html.escape(text)}</span>'
                    for state, text in lines)
    (slot or st).markdown(f'<div class="bn-status">{items}</div>', unsafe_allow_html=True)


def brand(slot=None) -> None:
    (slot or st).markdown("""
    <div class="bn-nav-brand">
      <div class="bn-nav-mark">BN</div>
      <div class="bn-nav-copy"><strong>Beyond Numbers</strong><small>DONNÉES ÉCONOMIQUES · MAROC</small></div>
    </div>""", unsafe_allow_html=True)
