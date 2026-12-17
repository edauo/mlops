"""Page « Simulateur financier » : hypothèses saisies par l'utilisateur, calcul déterministe."""

import pandas as pd
import streamlit as st

from frontend.core import api
from frontend.design.components import page_header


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


financial_simulator()
