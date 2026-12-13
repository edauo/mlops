import io
import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.finance import ScenarioRequest, run_scenarios, sensitivity


def test_financial_simulator_streamlit_journey(monkeypatch):
    scenario_request = ScenarioRequest.model_validate({
        "assumptions": {
            "initial_investment": 10000, "sale_price": 100, "monthly_units": 100,
            "fixed_costs": 3000, "variable_cost_per_unit": 40, "additional_monthly_costs": 0,
            "initial_working_capital": 2000, "owner_contribution": 12000,
            "loan_principal": 0, "annual_interest_rate_pct": 0, "loan_term_months": 0,
            "horizon_months": 12,
        }
    })
    results = run_scenarios(scenario_request).model_dump(mode="json")
    sensitivity_result = sensitivity(scenario_request).model_dump(mode="json")

    def fake_urlopen(request, timeout):
        path = request.full_url.split("/api/")[-1]
        if path == "indicators":
            result = [{"code": "cnss_declarants", "label": "Entreprises déclarantes CNSS", "dimension": "region", "grain": "year", "periods": ["2022-01-01"], "producer": "CNSS", "license": "ODbL", "quality_status": "PASS", "catalog_url": "https://www.data.gov.ma/", "resource_url": "https://www.data.gov.ma/", "retrieved_at": "2026-11-19", "dataset_version_id": 1, "source_resource_id": "fixture"}]
        elif path == "finance/validate":
            result = {"valid": True, "warnings": []}
        elif path == "finance/simulate":
            result = results
        elif path.startswith("finance/sensitivity"):
            result = sensitivity_result
        else:
            raise AssertionError(f"Requête inattendue: {path}")
        return io.BytesIO(json.dumps(result).encode())

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    ui = AppTest.from_file(Path(__file__).resolve().parents[1] / "frontend/home.py", default_timeout=20).run()
    ui.sidebar.radio[0].set_value("Simulateur financier").run()
    assert not ui.exception
    assert any("Simulateur financier" in item.value for item in ui.header)
    assert len(ui.dataframe) >= 2
    assert any("Trésorerie du scénario central" in item.value for item in ui.subheader)
