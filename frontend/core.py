"""Accès à l'API et utilitaires partagés par toutes les pages."""

import json
import urllib.request
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request

import pandas as pd
import streamlit as st

from app.config import Settings
from frontend.design.components import panel_title, status_lines

LABELS = {"region": "Régions", "sector": "Secteurs"}
FREQUENCIES = {"year": "Annuelle", "quarter": "Trimestrielle", "month": "Mensuelle"}
UNEMPLOYMENT_BENCHMARK_SERIES = "HCP_Chomage:Taux de chômage selon les tranches d'âge et le milieu (Trimestriel)"
UNEMPLOYMENT_BENCHMARK_CATEGORY = "Ensemble | National"
MODEL_LABELS = {"naive": "Naïve", "sarima": "SARIMA", "ridge": "Ridge", "rf": "Random Forest", "random_forest": "Random Forest"}
BASE = Settings().backend_url.rstrip("/")
FOCUS_LABELS = {"auto": "Lecture générale", "tendance": "Tendance", "comparaison": "Écarts entre séries",
                "rupture": "Ruptures et pics"}


def api(path, params=None, body=None, timeout=10):
    url = f"{BASE}/api/{path}"
    if params:
        url += "?" + urlencode(params, doseq=True)
    request = Request(url, data=json.dumps(body).encode() if body is not None else None,
                      headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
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
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except Exception:  # noqa: BLE001 - une section optionnelle ne doit jamais casser la page
        return None


def entities(dimension):
    return {row["code"]: row["label"] for row in api("regions" if dimension == "region" else "activity-sectors")}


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


def quarter_label(value):
    return f"T{(value.month - 1) // 3 + 1} {value.year}"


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
    panel_title("Expliquer ce graphe")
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


def render_sidebar_status():
    # The backend's LLM check may wait up to 5 s for the provider's model list.
    status = safe_api("assistant/status", timeout=8)
    if status is None:
        lines = [("down", "Service de données · injoignable")]
    else:
        lines = [
            ("ok", "Service de données · connecté"),
            ("ok" if status.get("llm_available") else "warn",
             f"Rédaction IA · {'disponible' if status.get('llm_available') else 'indisponible'}"),
            ("ok" if status.get("rag_index_available") else "warn",
             f"Index documentaire · {'prêt' if status.get('rag_index_available') else 'absent'}"),
        ]
    status_lines(lines, st.sidebar)
