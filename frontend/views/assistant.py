"""Page « Assistant » : questions en langage naturel, réponses sourcées."""

import uuid

import streamlit as st

from frontend.core import api
from frontend.design.components import page_header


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


assistant_page()
