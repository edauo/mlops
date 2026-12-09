import json
import os
import uuid
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import altair as alt
import pandas as pd
import streamlit as st

from app.config import Settings


LABELS = {"region": "Régions", "sector": "Secteurs"}
FREQUENCIES = {"year": "Annuelle", "quarter": "Trimestrielle", "month": "Mensuelle"}
BASE = Settings().backend_url.rstrip("/")


def api(path, params=None, body=None, headers=None):
    url = f"{BASE}/api/{path}"
    if params:
        url += "?" + urlencode(params, doseq=True)
    request_headers = {"Content-Type": "application/json"}
    request_headers.update(headers or {})
    request = Request(url, data=json.dumps(body).encode() if body is not None else None,
                      headers=request_headers)
    try:
        with urlopen(request, timeout=10) as response:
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


def api_optional(path):
    """Read an optional capability endpoint without treating expected 503 as UI failure."""
    request = Request(f"{BASE}/api/{path}", headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        try:
            detail = json.load(error).get("detail", "Service indisponible.")
        except (ValueError, OSError):
            detail = "Service indisponible."
        return error.code, {"detail": detail}
    except (URLError, OSError, ValueError):
        return 0, {"detail": "API inaccessible."}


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


def observatory(catalog):
    st.header("Observatoire économique")
    names = {row["code"]: row["label"] for row in catalog}
    indicator = st.selectbox("Indicateur", list(names), format_func=names.get)
    dimension, grain, rows = select_slice([row for row in catalog if row["code"] == indicator])
    periods = sorted({p for row in rows for p in row["periods"]}, reverse=True)
    period = st.selectbox("Période", periods, format_func=lambda p: period_label(p, grain))
    labels = entities(dimension)
    selected = st.multiselect(LABELS[dimension] + " à afficher", list(labels), format_func=labels.get,
                              placeholder="Toutes les catégories")
    with st.spinner("Lecture des observations…"):
        result = api("observations", {"indicator": indicator, "dimension": dimension, "period": period,
                                     "grain": grain, "entity": selected, "limit": 500})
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
                chart = alt.Chart(published).mark_bar(color="#087b70", cornerRadiusEnd=4).encode(
                    x=alt.X("Valeur:Q", title=observations[0]["unit"]),
                    y=alt.Y(f"{category_col}:N", sort="-x", title=None),
                    tooltip=[category_col, "Valeur", unit_col, period_col],
                ).properties(height=max(220, len(published) * 30))
                st.altair_chart(chart, width="stretch")
            with composition:
                chart = alt.Chart(published).mark_arc(innerRadius=65).encode(
                    theta=alt.Theta("Valeur:Q", stack=True),
                    color=alt.Color(f"{category_col}:N", legend=alt.Legend(title=None)),
                    tooltip=[category_col, "Valeur", unit_col, period_col],
                ).properties(height=360)
                st.altair_chart(chart, width="stretch")
                st.caption("Parts calculées uniquement sur les catégories affichées. Elles ne représentent ni une part du PIB ni une mesure de rentabilité.")
            with distribution:
                chart = alt.Chart(published).mark_bar(color="#d99b37").encode(
                    x=alt.X("Valeur:Q", bin=alt.Bin(maxbins=8), title=observations[0]["unit"]),
                    y=alt.Y("count():Q", title="Nombre de catégories"),
                    tooltip=[alt.Tooltip("count():Q", title="Catégories")],
                ).properties(height=320)
                st.altair_chart(chart, width="stretch")
                st.caption("Chaque barre regroupe les catégories dont la valeur observée tombe dans l’intervalle indiqué.")

            if st.button("Obtenir une explication IA de ces données", key="observatory-ai-explain"):
                category_names = ", ".join(published[category_col].astype(str))
                dimension_name = "régions" if dimension == "region" else "secteurs"
                question = (
                    f"Compare descriptivement les {dimension_name} suivants pour l’indicateur « {names[indicator]} » "
                    f"en période {period_label(period, grain)} : {category_names}. Explique en termes simples ce que "
                    "mesure cet indicateur, ce que les écarts observés permettent de dire, et ce qu’ils ne permettent "
                    "pas de conclure. Mentionne la couverture temporelle et propose une prochaine question utile. "
                    "Appuie chaque constat sur les observations et la définition de la source officielle."
                )
                with st.spinner("L’assistant vérifie les observations et prépare une explication…"):
                    explanation = api("assistant/chat", body={
                        "session_id": "observatory-" + str(uuid.uuid4()),
                        "message": question, "history": [], "simulation": None,
                    })
                st.markdown("#### Lecture guidée par l’assistant")
                st.markdown(explanation["answer"])
                st.caption(f"Génération : {explanation['provider']} · outil : {explanation.get('tool') or 'aucun'}")
                for item in explanation.get("sources", []):
                    st.markdown(f"[Source : {item['label']}]({item['url']}) · [Ressource officielle]({item['resource_url']})")
                for warning in explanation.get("warnings", []):
                    st.caption("Limite : " + warning)
        st.dataframe(data, hide_index=True, column_config={"Ressource": st.column_config.LinkColumn()})
        if result["has_more"]:
            st.info("Les 500 premières observations sont affichées. Affinez les filtres.")
        source(observations[0])
    st.caption(rows[0]["definition"])
    for note in rows[0]["limitations"]:
        st.caption(note)
    st.subheader("Évolution historique")
    if len(periods) < 2:
        st.info(f"Une seule période est disponible ({period_label(period, grain)}). Les variations temporelles sont indisponibles.")
        return
    entity = st.selectbox("Catégorie de la série", selected or list(labels), format_func=labels.get)
    if entity:
        series = api("timeseries", {"indicator": indicator, "dimension": dimension, "entity": entity, "grain": grain})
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


def comparator(catalog):
    st.header("Comparateur économique")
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
    st.header("Simulateur financier")
    st.write("Construisez une simulation à partir de vos hypothèses. Les résultats ne sont pas des prévisions ni un conseil financier.")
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
    st.dataframe(summary, hide_index=True, use_container_width=True)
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
    st.dataframe(impacts, hide_index=True, use_container_width=True)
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


def ml_experimental_status():
    st.header("Machine Learning — état expérimental")
    status = api("ml/status")
    inference_code, inference = api_optional("ml/ready")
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
    st.metric("API de prévision", "Prête" if inference_code == 200 else "Indisponible")
    st.caption(f"Décision de faisabilité : {status['decision']}")
    if status["recommendation"]:
        st.write(status["recommendation"])
    if inference_code != 200:
        readiness_detail = inference.get("detail", "aucun champion validé n'est chargé")
        st.info(f"Aucune prévision n'est publiée : {readiness_detail}.")
    else:
        st.success("Le service d'inférence est prêt. Les prévisions ne seront affichées qu'avec un modèle et un historique conformes au contrat.")
        api_key = os.environ.get("MEI_ML_API_KEY", "")
        if not api_key:
            st.warning("La clé d'accès ML n'est pas configurée côté serveur Streamlit.")
            return
        if not all(status.get(field) for field in ("series_id", "model_version", "frequency", "unit")):
            st.warning("La signature du modèle chargé ne fournit pas les métadonnées nécessaires à la prévision.")
            return
        with st.form("ml-forecast-form"):
            st.caption(
                f"Modèle {status['model_version']} · série {status['series_id']} · "
                f"fréquence {status['frequency']} · unité {status['unit']}"
            )
            forecast_origin = st.text_input("Origine de prévision (période après l'historique)")
            horizon = st.number_input("Horizon", min_value=1, max_value=12, value=1, step=1)
            history_json = st.text_area(
                "Historique chronologique au format JSON",
                value="",
                placeholder='[{"period_key":"2025-01","value":0.0},{"period_key":"2025-02","value":0.0}]',
            )
            submitted = st.form_submit_button("Calculer la prévision")
        if submitted:
            try:
                history = json.loads(history_json)
                if not isinstance(history, list):
                    raise ValueError("L'historique doit être une liste JSON de périodes/valeurs.")
            except (json.JSONDecodeError, ValueError) as error:
                st.error(str(error))
                return
            payload = {
                "series_id": status["series_id"],
                "forecast_origin": forecast_origin,
                "horizon": int(horizon),
                "frequency": status["frequency"],
                "unit": status["unit"],
                "model_version": status["model_version"],
                "history": history,
            }
            result = api("ml/forecast", body=payload, headers={"X-API-Key": api_key})
            st.dataframe(result["predictions"], hide_index=True, use_container_width=True)


def assistant_page():
    if "assistant_session_id" not in st.session_state:
        st.session_state.assistant_session_id = str(uuid.uuid4())
    if "assistant_messages" not in st.session_state:
        st.session_state.assistant_messages = []

    title, actions = st.columns([5, 1])
    title.header("Assistant IA")
    if actions.button("Nouvelle conversation", key="assistant-new-conversation", use_container_width=True):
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
            response = api("assistant/chat", body={"session_id": st.session_state.assistant_session_id,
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
        - Aucun modèle ML n'a été validé à ce jour; aucune prévision n'est publiée.
        - L'historique est conservé en mémoire de session Streamlit et côté API en mémoire de processus, sans stockage durable.
        """)


def main():
    st.set_page_config(page_title="Beyond Numbers", layout="wide")
    st.title("Beyond Numbers")
    pages = ["Accueil", "Observatoire", "Comparateur", "Simulateur financier", "Assistant IA", "Machine Learning", "Sources et méthodologie"]
    requested_page = st.query_params.get("page")
    default_index = pages.index(requested_page) if requested_page in pages else 0
    page = st.sidebar.radio("Navigation", pages, index=default_index, key="main_navigation")
    if page == "Assistant IA":
        assistant_page()
        return
    if page == "Machine Learning":
        ml_experimental_status()
        return
    with st.spinner("Lecture du catalogue…"):
        catalog = api("indicators")
    if not catalog:
        st.info("Aucun indicateur publié dans PostgreSQL.")
        return
    if page == "Accueil":
        st.header("Explorer l’économie marocaine")
        st.markdown("Consultez les observations publiées dans le catalogue, comparez les régions ou les secteurs et vérifiez les sources.")
        indicators, dimensions, periods = st.columns(3)
        indicators.metric("Indicateurs", len({r["code"] for r in catalog}))
        dimensions.metric("Ventilations", len({r["dimension"] for r in catalog}))
        periods.metric("Périodes publiées", len({p for r in catalog for p in r["periods"]}))
        st.caption("Données historiques issues des ressources publiées sur data.gov.ma.")
    elif page == "Observatoire":
        observatory(catalog)
    elif page == "Comparateur":
        comparator(catalog)
    elif page == "Simulateur financier":
        financial_simulator()
    elif page == "Machine Learning":
        ml_experimental_status()
    elif page == "Assistant IA":
        assistant_page()
    else:
        st.header("Sources et méthodologie")
        for row in catalog:
            st.subheader(row["label"] + " · " + LABELS[row["dimension"]])
            st.write(row["definition"])
            st.caption(f"{row['unit']} · {FREQUENCIES[row['grain']]} · {', '.join(period_label(p, row['grain']) for p in row['periods'])}")
            source(row)
            with st.expander("Provenance détaillée"):
                st.json({key: row[key] for key in ("dataset_id", "source_resource_id", "sha256", "transform_version")})
        st.write("Les variations exigent une série cohérente. Le score Min–Max pondéré exige deux indicateurs communs à poids positif. La sensibilité modifie chaque poids de ±20 % à tour de rôle.")


if __name__ == "__main__":
    main()
