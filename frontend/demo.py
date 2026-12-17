import csv
import math
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import altair as alt
import pandas as pd
import streamlit as st

from app.config import Settings
from frontend.design import tokens as t

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs" / "jalon_02_audit_donnees"


def format_number(value: int | float) -> str:
    return f"{value:,.0f}".replace(",", " ")


def load_regions() -> tuple[pd.DataFrame, str]:
    with (AUDIT / "preuves" / "releves_cnss.csv").open(encoding="utf-8") as stream:
        records = [
            {"Région": row["categorie"], "Déclarants": int(row["nombre"])}
            for row in csv.DictReader(stream)
            if row["ressource"] == "DATA-01" and row["type_ligne"] == "detail"
        ]
    with (AUDIT / "01_INVENTAIRE_SOURCES.csv").open(encoding="utf-8") as stream:
        source = next(row for row in csv.DictReader(stream) if row["id_audit"] == "DATA-01")
    return pd.DataFrame(records), source["apercu_url"]


def observatory() -> None:
    st.header("Où se concentrent les entreprises déclarantes ?")
    st.caption("CNSS · Maroc · 2022 · Relevé historique de l’aperçu officiel")
    regions, source = load_regions()
    left, right = st.columns(2)
    left.metric("Entreprises déclarantes", format_number(regions["Déclarants"].sum()))
    right.metric("Régions couvertes", len(regions))
    selection = st.multiselect(
        "Régions à comparer",
        regions["Région"].tolist(),
        default=["Grand Casablanca-Settat", "Rabat-Salé-Kénitra"],
    )
    data = regions[regions["Région"].isin(selection)] if selection else regions
    chart = alt.Chart(data).mark_bar(cornerRadiusEnd=5, color=t.ACCENT).encode(
        x=alt.X("Déclarants:Q", title="Nombre d’entreprises déclarantes"),
        y=alt.Y("Région:N", sort="-x", title=None),
        tooltip=["Région", alt.Tooltip("Déclarants:Q", format=",d")],
    )
    st.altair_chart(chart, width="stretch")
    st.dataframe(data.sort_values("Déclarants", ascending=False), hide_index=True)
    st.caption(
        "Le grain est régional. Le nombre de déclarants CNSS mesure l’activité déclarée "
        "sur ce périmètre. La demande locale et les coûts d’un projet restent à estimer séparément."
    )
    st.link_button("Ouvrir la source officielle sur data.gov.ma", source)


def simulation() -> None:
    st.header("Combien de ventes faut-il pour couvrir les charges ?")
    st.caption("Exemple fictif de commerce mono-offre · Hypothèses modifiables · Montants en MAD")
    pricing, activity, cash = st.columns(3)
    with pricing:
        price = st.number_input("Prix unitaire", min_value=1, value=100, step=5)
        variable = st.number_input("Coût variable unitaire", min_value=0, value=60, step=5)
    with activity:
        units = st.number_input("Ventes mensuelles", min_value=0, value=120, step=5)
        fixed = st.number_input("Charges fixes mensuelles", min_value=0, value=4000, step=100)
    with cash:
        initial = st.number_input("Trésorerie initiale", min_value=0, value=15000, step=500)
        investment = st.number_input("Investissement à M0", min_value=0, value=12000, step=500)
    stress = st.slider("Baisse des ventes à tester", min_value=0, max_value=100, value=25, step=5)
    margin = price - variable
    stressed_units = units * (100 - stress) // 100
    base_profit = units * margin - fixed
    stress_profit = stressed_units * margin - fixed
    threshold = math.ceil(fixed / margin) if margin > 0 else None
    first, second, third = st.columns(3)
    first.metric("Seuil mensuel", f"{format_number(threshold)} ventes" if threshold is not None else "Inatteignable")
    second.metric("Résultat mensuel · référence", f"{format_number(base_profit)} MAD")
    third.metric("Résultat mensuel · baisse", f"{format_number(stress_profit)} MAD")
    monthly = [
        {"Mois": month, "Scénario": name, "Solde (MAD)": initial - investment + month * profit}
        for name, profit in (("Référence", base_profit), ("Baisse des ventes", stress_profit))
        for month in range(13)
    ]
    st.line_chart(pd.DataFrame(monthly), x="Mois", y="Solde (MAD)", color="Scénario")
    first_negative = next(
        (month for month in range(13) if initial - investment + month * stress_profit < 0),
        None,
    )
    if first_negative is not None:
        st.warning(f"Avec {stressed_units} ventes par mois, le solde devient négatif à M{first_negative}.")
    else:
        st.info(f"Avec {stressed_units} ventes par mois, le solde reste positif ou nul jusqu’à M12.")
    st.caption("Hypothèses de démo · mêmes volumes chaque mois, paiement immédiat, hors fiscalité.")


def main() -> None:
    st.set_page_config(page_title="Beyond Numbers · Démonstration", layout="wide")
    st.title("Beyond Numbers")
    st.markdown("**Intelligence économique et simulation financière au Maroc**")
    st.caption("Démonstration · Données historiques CNSS et hypothèses financières fictives")
    observatory_tab, simulation_tab = st.tabs(["Observatoire économique", "Simulateur financier"])
    with observatory_tab:
        observatory()
    with simulation_tab:
        simulation()
    try:
        with urlopen(f"{Settings().backend_url.rstrip('/')}/health", timeout=2) as response:
            st.caption(f"Socle FastAPI et PostgreSQL · contrôle HTTP {response.status}")
    except (HTTPError, URLError, OSError):
        st.caption("Socle FastAPI et PostgreSQL · contrôle de disponibilité non confirmé")


if __name__ == "__main__":
    main()
