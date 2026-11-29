from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.finance import (
    FinanceAssumptions,
    ScenarioFactors,
    ScenarioRequest,
    ScenarioSet,
    run_scenarios,
    sensitivity,
    simulate,
)
from app.main import create_app


DEFAULT = FinanceAssumptions(
    initial_investment=Decimal("10000"), sale_price=Decimal("100"), monthly_units=Decimal("100"),
    fixed_costs=Decimal("3000"), variable_cost_per_unit=Decimal("40"),
    initial_working_capital=Decimal("2000"), owner_contribution=Decimal("12000"), horizon_months=12,
)
FACTORS = ScenarioFactors(volume=1, price=1, variable_cost=1, fixed_cost=1)


def test_basic_financial_formulas_and_cash_are_separate():
    result = simulate(DEFAULT, FACTORS, "central")
    assert result.revenue_total == Decimal("120000.00")
    assert result.variable_costs_total == Decimal("48000.00")
    assert result.contribution_margin_total == Decimal("72000.00")
    assert result.operating_result_total == Decimal("36000.00")
    assert result.break_even_units == Decimal("50.00")
    assert result.break_even_revenue == Decimal("5000.00")
    assert result.initial_cash_position == Decimal("0.00")
    assert result.ending_cash == Decimal("36000.00")
    assert result.monthly[0].operating_result == Decimal("3000.00")
    assert result.monthly[0].cumulative_cash == Decimal("3000.00")


def test_zero_and_negative_margin_have_no_finite_break_even():
    no_margin = DEFAULT.model_copy(update={"sale_price": Decimal("40")})
    negative = DEFAULT.model_copy(update={"sale_price": Decimal("30")})
    assert simulate(no_margin, FACTORS, "central").break_even_units is None
    assert simulate(negative, FACTORS, "central").break_even_revenue is None
    assert simulate(negative, FACTORS, "central").operating_result_total < 0


def test_large_investment_and_underfunding_can_leave_cash_negative():
    assumptions = DEFAULT.model_copy(update={"initial_investment": Decimal("1000000"), "owner_contribution": Decimal("0")})
    result = simulate(assumptions, FACTORS, "central")
    assert result.initial_cash_position < 0
    assert result.ending_cash < 0
    assert result.payback_month is None


def test_annuity_loan_separates_interest_and_principal_from_operating_result():
    assumptions = DEFAULT.model_copy(update={
        "loan_principal": Decimal("12000"), "annual_interest_rate_pct": Decimal("12"),
        "loan_term_months": 12,
    })
    result = simulate(assumptions, FACTORS, "central")
    assert result.interest_total > 0
    assert result.monthly[0].loan_principal_repaid > 0
    assert result.monthly[0].operating_result == Decimal("3000.00")
    assert result.monthly[0].cash_out > result.monthly[0].variable_costs + result.monthly[0].fixed_costs


def test_scenario_reproducibility_and_configurable_factors():
    request = ScenarioRequest(assumptions=DEFAULT)
    first = run_scenarios(request)
    assert first == run_scenarios(request)
    assert set(first.results) == {"unfavorable", "central", "favorable"}
    custom = ScenarioSet(
        unfavorable=ScenarioFactors(volume=1, price=1, variable_cost=1, fixed_cost=1),
        central=ScenarioFactors(volume=0, price=1, variable_cost=1, fixed_cost=1),
        favorable=ScenarioFactors(volume=2, price=1, variable_cost=1, fixed_cost=1),
    )
    changed = run_scenarios(ScenarioRequest(assumptions=DEFAULT, scenarios=custom))
    assert changed.results["central"].revenue_total == 0
    assert changed.results["favorable"].revenue_total == Decimal("240000.00")


def test_invalid_financing_and_negative_input_rejected():
    with pytest.raises(ValidationError):
        FinanceAssumptions(loan_principal=1000, loan_term_months=0)
    with pytest.raises(ValidationError):
        FinanceAssumptions(fixed_costs=-1)
    with pytest.raises(ValidationError):
        FinanceAssumptions(annual_interest_rate_pct=1, loan_principal=0)


def test_sensitivity_is_repeatable_and_ranks_parameters():
    request = ScenarioRequest(assumptions=DEFAULT)
    result = sensitivity(request)
    assert result == sensitivity(request)
    assert len(result.impacts) == 9
    assert result.most_influential[0] == "sale_price"
    assert result.perturbation_pct == 10


def test_financial_api_validation_simulation_comparison_and_sensitivity():
    with TestClient(create_app()) as client:
        assumptions = DEFAULT.model_dump(mode="json")
        validation = client.post("/api/finance/validate", json=assumptions)
        assert validation.status_code == 200
        assert validation.json()["valid"] is True
        payload = {"assumptions": assumptions}
        response = client.post("/api/finance/simulate", json=payload)
        assert response.status_code == 200
        assert set(response.json()["results"]) == {"unfavorable", "central", "favorable"}
        assert client.post("/api/finance/scenarios", json=payload).json() == response.json()
        sensitivity_response = client.post("/api/finance/sensitivity", json=payload)
        assert sensitivity_response.status_code == 200
        assert len(sensitivity_response.json()["impacts"]) == 9
        invalid = client.post("/api/finance/simulate", json={"assumptions": {"sale_price": -5}})
        assert invalid.status_code == 422

