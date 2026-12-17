"""Page « Mon parcours » : l'accompagnement guidé en cinq étapes.

1. Profil · 2. Diagnostic · 3. Questions guidées · 4. Scénario · 5. Synthèse.

Les questions sont fournies par ``/api/journey/plan`` sous forme de requêtes
« Expliquer ce graphe » ; chaque réponse est calculée sur Gold par
``/api/assistant/explain-chart``. La page reçoit les fonctions d'appel API de
``home.py`` pour garder le même comportement d'erreur.
"""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

STEP_TITLES = {"diagnostic": "2 · Diagnostic", "questions": "3 · Questions guidées",
               "scenario": "4 · Scénario", "summary": "5 · Synthèse"}
STATE = "journey"


def _state() -> dict:
    if STATE not in st.session_state:
        st.session_state[STATE] = {"plan": None, "answers": {}, "simulation": None, "key": None}
    return st.session_state[STATE]


def _fr(value) -> str:
    if value is None:
        return "—"
    text = f"{float(value):,.2f}".replace(",", " ")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")


def _profile_step(api, state):
    profiles = {item["id"]: item for item in api("journey/profiles")["items"]}
    st.markdown('<div class="bn-panel-title">1 · Votre profil</div>', unsafe_allow_html=True)
    profile = st.radio("Vous êtes", list(profiles), format_func=lambda key: profiles[key]["label"],
                       horizontal=True, key="journey-profile")
    st.caption(profiles[profile]["pitch"])
    context = {}
    columns = st.columns(len(profiles[profile]["fields"]))
    for column, field in zip(columns, profiles[profile]["fields"]):
        options = {item["value"]: item["label"] for item in field["options"]}
        context[field["key"]] = column.selectbox(field["label"], list(options), format_func=options.get,
                                                 key=f"journey-{profile}-{field['key']}")
    st.caption("Vos choix restent dans cette session ; aucun compte n'est créé.")
    key = (profile, tuple(sorted(context.items())))
    if st.button("Préparer mon parcours", key="journey-start", type="primary"):
        state.update(plan=api("journey/plan", body={"profile": profile, "context": context}),
                     answers={}, simulation=None, key=key)
    elif state["plan"] and state["key"] != key:
        st.info("Vos choix ont changé : cliquez sur « Préparer mon parcours » pour mettre à jour les questions.")
    return profile, context


def _series_chart(safe_api, request):
    frames = []
    for series in request["series"]:
        params = {"domain": series["domain"], "indicator": series["indicator"], "limit": 500}
        for dimension in ("geography", "sector", "category"):
            if series.get(dimension):
                params[dimension] = series[dimension]
        if request.get("start"):
            params["start"] = request["start"]
        data = safe_api("gold/timeseries", params)
        if not data or not data.get("items"):
            continue
        frame = pd.DataFrame(data["items"])[["starts_on", "value"]]
        frame["Série"] = series["label"]
        frames.append(frame)
    if not frames:
        return
    data = pd.concat(frames)
    data["starts_on"] = pd.to_datetime(data["starts_on"])
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    chart = alt.Chart(data).mark_line(point=len(data) < 40).encode(
        x=alt.X("starts_on:T", title=None), y=alt.Y("value:Q", title=None, scale=alt.Scale(zero=False)),
        color=alt.Color("Série:N", legend=alt.Legend(orient="bottom", title=None)),
        tooltip=["Série", alt.Tooltip("starts_on:T", title="Période"), alt.Tooltip("value:Q", title="Valeur")])
    st.altair_chart(chart.properties(height=240), width="stretch")


def _answer_card(safe_api, state, question):
    with st.container(border=True):
        st.markdown(f"**{question['question']}**")
        st.caption(question["why"])
        result = state["answers"].get(question["id"])
        if result is None:
            if st.button("Répondre avec les données", key=f"journey-ask-{question['id']}"):
                with st.spinner("Lecture des séries Gold et rédaction de la réponse…"):
                    result = safe_api("assistant/explain-chart", body=question["request"], timeout=60)
                if result is None:
                    st.warning("Réponse indisponible pour le moment (API, base Gold ou LLM injoignable).")
                    return
                state["answers"][question["id"]] = result
            else:
                return
        st.markdown(result["answer"])
        figures = [stats for stats in result.get("stats", []) if stats.get("last")]
        if figures:
            for column, stats in zip(st.columns(min(len(figures), 3)), figures[:3]):
                change = (stats.get("change_over_window") or {}).get("absolute_change")
                column.metric(stats["label"], f"{_fr(stats['last']['value'])} {stats.get('unit') or ''}".strip(),
                              delta=None if change is None else _fr(change), delta_color="off",
                              help=f"Dernière période publiée : {str(stats['last']['period'])[:10]}")
        _series_chart(safe_api, question["request"])
        for limit in question["limits"] + result.get("warnings", []):
            st.caption("Limite : " + limit)
        links = " · ".join(f"[{item['label']}]({item['url']})" for item in result.get("sources", []))
        if links:
            st.caption("Sources data.gov.ma : " + links)
        if result.get("provider") in {"deterministic", "deterministic_fallback"}:
            st.caption("Résumé déterministe · le LLM n'a pas rédigé ce texte.")


def _questions(safe_api, state, step):
    items = [q for q in state["plan"]["questions"] if q["step"] == step]
    pending = [q for q in items if q["id"] not in state["answers"]]
    if len(pending) > 1 and st.button(f"Répondre aux {len(pending)} questions", key=f"journey-all-{step}"):
        with st.spinner("Lecture des séries Gold et rédaction des réponses…"):
            for question in pending:
                result = safe_api("assistant/explain-chart", body=question["request"], timeout=60)
                if result is not None:
                    state["answers"][question["id"]] = result
    for question in items:
        _answer_card(safe_api, state, question)


def _simulation_step(api, state):
    st.write("Testez la rentabilité de votre projet avec vos propres hypothèses, sous trois scénarios.")
    columns = st.columns(3)
    assumptions = {
        "initial_investment": columns[0].number_input("Investissement initial (MAD)", min_value=0.0, value=50000.0, key="journey-investment"),
        "sale_price": columns[1].number_input("Prix de vente unitaire (MAD)", min_value=0.0, value=100.0, key="journey-price"),
        "monthly_units": columns[2].number_input("Ventes par mois (unités)", min_value=0.0, value=300.0, key="journey-units"),
        "fixed_costs": columns[0].number_input("Coûts fixes mensuels (MAD)", min_value=0.0, value=8000.0, key="journey-fixed"),
        "variable_cost_per_unit": columns[1].number_input("Coût variable unitaire (MAD)", min_value=0.0, value=55.0, key="journey-variable"),
        "owner_contribution": columns[2].number_input("Apport personnel (MAD)", min_value=0.0, value=60000.0, key="journey-contribution"),
        "initial_working_capital": columns[0].number_input("Fonds de roulement (MAD)", min_value=0.0, value=10000.0, key="journey-working-capital"),
        "horizon_months": columns[1].number_input("Horizon (mois)", min_value=1, max_value=60, value=12, key="journey-horizon"),
    }
    if st.button("Simuler les trois scénarios", key="journey-simulate", type="primary"):
        state["simulation"] = api("finance/simulate", body={"assumptions": assumptions})
    if not state["simulation"]:
        return
    names = {"unfavorable": "Défavorable", "central": "Central", "favorable": "Favorable"}
    rows = [{"Scénario": names.get(key, key), "Chiffre d'affaires": _fr(item["revenue_total"]),
             "Résultat d'exploitation": _fr(item["operating_result_total"]),
             "Trésorerie finale": _fr(item["ending_cash"]),
             "Mois de retour": _fr(item["payback_month"]) if item.get("payback_month") is not None else "Hors horizon"}
            for key, item in state["simulation"]["results"].items()]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("Hypothèses saisies par vous : la simulation ne prédit pas votre activité réelle.")


def _summary_step(api, state, profile, context):
    answered = len(state["answers"])
    total = len(state["plan"]["questions"])
    st.write(f"{answered} question(s) sur {total} ont une réponse"
             + (" ; la simulation est incluse." if state["simulation"] else "."))
    if not answered and not state["simulation"]:
        st.info("Répondez à au moins une question pour composer votre synthèse.")
        return
    if st.button("Composer ma synthèse", key="journey-summary", type="primary"):
        body = {"profile": profile, "context": context,
                "answers": [{"question_id": key, "result": value} for key, value in state["answers"].items()],
                "simulation": state["simulation"]}
        state["summary"] = api("journey/summary", body=body, timeout=30)
    summary = state.get("summary")
    if summary:
        with st.container(border=True):
            st.markdown(summary["markdown"])
        st.download_button("Télécharger la synthèse (.md)", summary["markdown"].encode("utf-8"),
                           file_name="synthese-beyond-numbers.md", mime="text/markdown", key="journey-download")


def journey_page(api, safe_api, page_header):
    page_header("Accompagner", "Mon parcours",
                "Un parcours guidé en cinq étapes, à partir des seules données officielles de data.gov.ma.")
    state = _state()
    with st.container(border=True):
        profile, context = _profile_step(api, state)
    if not state["plan"] or state["key"] != (profile, tuple(sorted(context.items()))):
        return
    labels = " · ".join(state["plan"]["context_labels"].values())
    st.caption(f"Parcours préparé pour : {state['plan']['profile_label']} · {labels}")
    diagnostic, questions, scenario, summary = st.tabs(list(STEP_TITLES.values()))
    with diagnostic:
        _questions(safe_api, state, "diagnostic")
    with questions:
        _questions(safe_api, state, "questions")
    with scenario:
        if state["plan"]["scenario"] == "simulation":
            _simulation_step(api, state)
        else:
            _questions(safe_api, state, "scenario")
    with summary:
        _summary_step(api, state, profile, context)
        st.markdown("**Et maintenant ?**")
        for action in state["plan"]["next_actions"]:
            st.markdown(f"- {action}")
