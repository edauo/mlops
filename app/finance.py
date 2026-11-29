"""Deterministic financial simulation based on user supplied assumptions."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator


ZERO = Decimal("0")
CENT = Decimal("0.01")
Money = Annotated[Decimal, Field(ge=0, max_digits=16, decimal_places=2)]
Factor = Annotated[Decimal, Field(ge=0, le=5, max_digits=8, decimal_places=4)]


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class FinanceAssumptions(BaseModel):
    initial_investment: Money = Decimal("0")
    sale_price: Money = Decimal("0")
    monthly_units: Annotated[Decimal, Field(ge=0, le=100000000, max_digits=16, decimal_places=4)] = Decimal("0")
    fixed_costs: Money = Decimal("0")
    variable_cost_per_unit: Money = Decimal("0")
    additional_monthly_costs: Money = Decimal("0")
    initial_working_capital: Money = Decimal("0")
    owner_contribution: Money = Decimal("0")
    loan_principal: Money = Decimal("0")
    annual_interest_rate_pct: Annotated[Decimal, Field(ge=0, le=100, max_digits=6, decimal_places=3)] = Decimal("0")
    loan_term_months: Annotated[int, Field(ge=0, le=360)] = 0
    horizon_months: Annotated[int, Field(ge=1, le=60)] = 12

    @model_validator(mode="after")
    def financing_is_consistent(self):
        if self.loan_principal > 0 and self.loan_term_months < 1:
            raise ValueError("Une durée de remboursement est requise si un prêt est saisi.")
        if self.loan_principal == 0 and self.annual_interest_rate_pct > 0:
            raise ValueError("Le taux d'intérêt doit être nul sans prêt.")
        return self


class ScenarioFactors(BaseModel):
    volume: Factor
    price: Factor
    variable_cost: Factor
    fixed_cost: Factor


class ScenarioSet(BaseModel):
    unfavorable: ScenarioFactors = ScenarioFactors(volume=Decimal("0.8"), price=Decimal("0.95"), variable_cost=Decimal("1.1"), fixed_cost=Decimal("1.1"))
    central: ScenarioFactors = ScenarioFactors(volume=Decimal("1"), price=Decimal("1"), variable_cost=Decimal("1"), fixed_cost=Decimal("1"))
    favorable: ScenarioFactors = ScenarioFactors(volume=Decimal("1.2"), price=Decimal("1.05"), variable_cost=Decimal("0.95"), fixed_cost=Decimal("0.95"))


class ScenarioRequest(BaseModel):
    assumptions: FinanceAssumptions
    scenarios: ScenarioSet = ScenarioSet()


class MonthlyResult(BaseModel):
    month: int
    units: Decimal
    revenue: Decimal
    variable_costs: Decimal
    fixed_costs: Decimal
    additional_costs: Decimal
    operating_result: Decimal
    loan_interest: Decimal
    loan_principal_repaid: Decimal
    cash_in: Decimal
    cash_out: Decimal
    monthly_cash_flow: Decimal
    cumulative_cash: Decimal


class SimulationResult(BaseModel):
    assumptions_type: Literal["user_hypotheses"] = "user_hypotheses"
    currency: Literal["MAD"] = "MAD"
    scenario: str
    revenue_total: Decimal
    variable_costs_total: Decimal
    contribution_margin_total: Decimal
    operating_result_total: Decimal
    interest_total: Decimal
    result_before_tax_total: Decimal
    break_even_units: Decimal | None
    break_even_revenue: Decimal | None
    initial_cash_position: Decimal
    ending_cash: Decimal
    payback_month: Decimal | None
    roi_pct: Decimal | None
    monthly: list[MonthlyResult]


class SensitivityResult(BaseModel):
    metric_baseline: dict[str, Decimal | None]
    impacts: list[dict[str, Decimal | str | None]]
    most_influential: list[str]
    perturbation_pct: Decimal


class SimulationResponse(BaseModel):
    results: dict[str, SimulationResult]


class ValidateResponse(BaseModel):
    valid: Literal[True]
    warnings: list[str]


def monthly_debt_service(assumptions: FinanceAssumptions) -> Decimal:
    principal = assumptions.loan_principal
    months = assumptions.loan_term_months
    if principal == 0 or months == 0:
        return ZERO
    monthly_rate = assumptions.annual_interest_rate_pct / Decimal("1200")
    if monthly_rate == 0:
        return principal / months
    return principal * monthly_rate / (1 - (1 + monthly_rate) ** (-months))


def simulate(assumptions: FinanceAssumptions, factors: ScenarioFactors, name: str) -> SimulationResult:
    price = assumptions.sale_price * factors.price
    units = assumptions.monthly_units * factors.volume
    variable_unit = assumptions.variable_cost_per_unit * factors.variable_cost
    fixed = assumptions.fixed_costs * factors.fixed_cost
    additional = assumptions.additional_monthly_costs * factors.fixed_cost
    unit_margin = price - variable_unit
    fixed_total = fixed + additional
    break_even_units = (fixed_total / unit_margin) if unit_margin > 0 else None
    break_even_revenue = (break_even_units * price) if break_even_units is not None else None

    debt_payment = monthly_debt_service(assumptions)
    monthly_rate = assumptions.annual_interest_rate_pct / Decimal("1200")
    debt_balance = assumptions.loan_principal
    initial_cash = assumptions.owner_contribution + assumptions.loan_principal - assumptions.initial_investment - assumptions.initial_working_capital
    cumulative_cash = initial_cash
    cumulative_operating_after_interest = ZERO
    target_recovery = assumptions.initial_investment + assumptions.initial_working_capital
    payback = Decimal("0") if target_recovery == 0 else None
    rows = []
    revenue_total = variable_total = operating_total = interest_total = ZERO

    for month in range(1, assumptions.horizon_months + 1):
        revenue = money(price * units)
        variable_costs = money(variable_unit * units)
        monthly_fixed = money(fixed)
        monthly_additional = money(additional)
        operating_result = money(revenue - variable_costs - monthly_fixed - monthly_additional)
        interest = money(debt_balance * monthly_rate) if debt_balance else ZERO
        principal_repaid = ZERO
        debt_outflow = ZERO
        if debt_balance > 0 and month <= assumptions.loan_term_months:
            debt_outflow = min(debt_payment, debt_balance + interest)
            principal_repaid = min(debt_balance, money(debt_outflow - interest))
            debt_balance = max(ZERO, money(debt_balance - principal_repaid))
        cash_in = revenue
        cash_out = money(variable_costs + monthly_fixed + monthly_additional + debt_outflow)
        net_cash = money(cash_in - cash_out)
        cumulative_cash = money(cumulative_cash + net_cash)
        cumulative_operating_after_interest = money(cumulative_operating_after_interest + operating_result - interest)
        if payback is None and cumulative_operating_after_interest >= target_recovery:
            previous = cumulative_operating_after_interest - operating_result + interest
            period_flow = operating_result - interest
            payback = Decimal(month - 1) + ((target_recovery - previous) / period_flow if period_flow > 0 else ZERO)
        rows.append(MonthlyResult(
            month=month, units=units, revenue=revenue, variable_costs=variable_costs,
            fixed_costs=monthly_fixed, additional_costs=monthly_additional,
            operating_result=operating_result, loan_interest=interest,
            loan_principal_repaid=principal_repaid, cash_in=cash_in, cash_out=cash_out,
            monthly_cash_flow=net_cash, cumulative_cash=cumulative_cash,
        ))
        revenue_total += revenue
        variable_total += variable_costs
        operating_total += operating_result
        interest_total += interest

    result_before_tax = money(operating_total - interest_total)
    invested_capital = assumptions.initial_investment + assumptions.initial_working_capital
    roi = money((result_before_tax - invested_capital) / invested_capital * 100) if invested_capital > 0 else None
    return SimulationResult(
        scenario=name, revenue_total=money(revenue_total), variable_costs_total=money(variable_total),
        contribution_margin_total=money(revenue_total - variable_total), operating_result_total=money(operating_total),
        interest_total=money(interest_total), result_before_tax_total=result_before_tax,
        break_even_units=break_even_units.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if break_even_units is not None else None,
        break_even_revenue=money(break_even_revenue) if break_even_revenue is not None else None,
        initial_cash_position=money(initial_cash), ending_cash=money(cumulative_cash),
        payback_month=payback.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if payback is not None else None,
        roi_pct=roi, monthly=rows,
    )


def run_scenarios(request: ScenarioRequest) -> SimulationResponse:
    assumptions = request.assumptions
    results = {
        name: simulate(assumptions, getattr(request.scenarios, name), name)
        for name in ("unfavorable", "central", "favorable")
    }
    return SimulationResponse(results=results)


def sensitivity(request: ScenarioRequest, perturbation_pct: Decimal = Decimal("10")) -> SensitivityResult:
    base_factors = request.scenarios.central
    base = simulate(request.assumptions, base_factors, "central")
    baseline = {"result_before_tax_total": base.result_before_tax_total, "ending_cash": base.ending_cash,
                "break_even_units": base.break_even_units, "roi_pct": base.roi_pct}
    fields = {
        "monthly_units": "volume", "sale_price": "price", "variable_cost_per_unit": "variable_cost",
        "fixed_costs": "fixed_cost", "additional_monthly_costs": "fixed_cost",
        "initial_investment": None, "initial_working_capital": None,
        "loan_principal": None, "annual_interest_rate_pct": None,
    }
    impacts = []
    rankings = []
    delta = perturbation_pct / Decimal("100")
    for field, factor_field in fields.items():
        scenario_impacts = []
        for direction in (Decimal("-1"), Decimal("1")):
            assumptions = request.assumptions.model_copy(update={field: getattr(request.assumptions, field) * (1 + direction * delta)})
            factors = base_factors.model_copy() if factor_field is None else base_factors.model_copy(
                update={factor_field: getattr(base_factors, factor_field)}
            )
            result = simulate(assumptions, factors, "sensitivity")
            scenario_impacts.append(result)
        low, high = scenario_impacts
        effect = {"parameter": field, "result_before_tax_min": low.result_before_tax_total - base.result_before_tax_total,
                  "result_before_tax_max": high.result_before_tax_total - base.result_before_tax_total,
                  "ending_cash_min": low.ending_cash - base.ending_cash, "ending_cash_max": high.ending_cash - base.ending_cash,
                  "break_even_units_min": low.break_even_units - base.break_even_units if low.break_even_units is not None and base.break_even_units is not None else None,
                  "break_even_units_max": high.break_even_units - base.break_even_units if high.break_even_units is not None and base.break_even_units is not None else None,
                  "roi_pct_min": low.roi_pct - base.roi_pct if low.roi_pct is not None and base.roi_pct is not None else None,
                  "roi_pct_max": high.roi_pct - base.roi_pct if high.roi_pct is not None and base.roi_pct is not None else None}
        impacts.append(effect)
        index = sum((abs(value) / max(abs(base_value or ZERO), Decimal("1"))
                     for key, value in effect.items() if key not in ("parameter",) and value is not None
                     for base_value in [baseline["ending_cash"] if "ending_cash" in key else baseline["result_before_tax_total"] if "result_before_tax" in key else baseline["break_even_units"] if "break_even" in key else baseline["roi_pct"]]), ZERO)
        rankings.append((index, field))
    most_influential = [field for _, field in sorted(rankings, reverse=True)]
    return SensitivityResult(metric_baseline=baseline, impacts=impacts, most_influential=most_influential,
                             perturbation_pct=perturbation_pct)


router = APIRouter(prefix="/api/finance", tags=["Simulateur financier"])


@router.post("/validate", response_model=ValidateResponse, summary="Valider des hypothèses financières")
async def validate_assumptions(assumptions: FinanceAssumptions):
    warnings = []
    if assumptions.sale_price <= assumptions.variable_cost_per_unit:
        warnings.append("La marge unitaire est nulle ou négative. Aucun seuil de rentabilité fini ne sera calculé.")
    if assumptions.owner_contribution + assumptions.loan_principal < assumptions.initial_investment + assumptions.initial_working_capital:
        warnings.append("Le financement initial est inférieur à l'investissement et au fonds de roulement.")
    return ValidateResponse(valid=True, warnings=warnings)


@router.post("/simulate", response_model=SimulationResponse, summary="Simuler les trois scénarios déterministes")
async def simulate_endpoint(request: ScenarioRequest):
    return run_scenarios(request)


@router.post("/scenarios", response_model=SimulationResponse, summary="Comparer les scénarios défavorable, central et favorable")
async def compare_scenarios(request: ScenarioRequest):
    return run_scenarios(request)


@router.post("/sensitivity", response_model=SensitivityResult, summary="Mesurer la sensibilité par variation unitaire")
async def sensitivity_endpoint(request: ScenarioRequest, perturbation_pct: Annotated[Decimal, Field(ge=1, le=50)] = Decimal("10")):
    return sensitivity(request, perturbation_pct)
