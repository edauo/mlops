"""Validate numeric statements against the values and periods in tool evidence."""

from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation


NUMBER = re.compile(r"(?<![\w])[-+]?\d+(?:[.,\u202f\u00a0 ]\d+)*(?:[.,]\d+)?(?!\w)")
ISO_DATE = re.compile(r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b")


def _evidence_dates(value, key: str = "") -> set[str]:
    dates: set[str] = set()
    if isinstance(value, dict):
        for child_key, child in value.items():
            if child_key in {"starts_on", "ends_on", "date", "observation_date"} and child is not None:
                dates.update(ISO_DATE.findall(str(child)))
            dates.update(_evidence_dates(child, child_key))
    elif isinstance(value, list):
        for child in value:
            dates.update(_evidence_dates(child, key))
    return dates


def _numeric_values(value, key: str = "") -> set[Decimal]:
    found: set[Decimal] = set()
    if isinstance(value, dict):
        for child_key, child in value.items():
            if child_key in {"value", "absolute_change", "relative_change_pct", "mean", "median", "minimum", "maximum",
                             "revenue_total", "variable_costs_total", "contribution_margin_total", "operating_result_total",
                             "interest_total", "result_before_tax_total", "break_even_units", "break_even_revenue",
                             "initial_cash_position", "ending_cash", "payback_month", "roi_pct", "units", "revenue",
                             "monthly_cash_flow", "cumulative_cash", "fixed_costs", "additional_costs", "cash_in", "cash_out",
                             "loan_interest", "loan_principal_repaid", "sale_price", "monthly_units", "fixed_costs",
                             "variable_cost_per_unit", "initial_investment", "initial_working_capital", "owner_contribution",
                             "loan_principal", "annual_interest_rate_pct", "volume", "price", "variable_cost", "fixed_cost",
                             "horizon_months", "loan_term_months"}:
                found.update(_numeric_values(child, child_key))
            elif child_key in {"starts_on", "period", "first_period", "last_period"}:
                found.update(_numeric_values(child, child_key))
            elif child_key not in {"source", "sources", "resource_url", "catalog_url", "url", "sha256", "dataset_id",
                                   "dataset_version_id", "source_resource_id", "indicator_code", "entity", "id", "code"}:
                found.update(_numeric_values(child, child_key))
    elif isinstance(value, list):
        for child in value:
            found.update(_numeric_values(child, key))
    elif value is not None and (key in {"value", "absolute_change", "relative_change_pct", "mean", "median", "minimum", "maximum",
                                       "revenue_total", "variable_costs_total", "contribution_margin_total", "operating_result_total",
                                       "interest_total", "result_before_tax_total", "break_even_units", "break_even_revenue",
                                       "initial_cash_position", "ending_cash", "payback_month", "roi_pct", "units", "revenue",
                                       "monthly_cash_flow", "cumulative_cash", "fixed_costs", "additional_costs", "cash_in", "cash_out",
                                       "loan_interest", "loan_principal_repaid", "sale_price", "monthly_units", "variable_cost_per_unit",
                                       "initial_investment", "initial_working_capital", "owner_contribution", "loan_principal",
                                       "annual_interest_rate_pct", "volume", "price", "variable_cost", "fixed_cost",
                                       "horizon_months", "loan_term_months", "starts_on",
                                       "period", "first_period", "last_period"}):
        raw = str(value)
        tokens = re.findall(r"\b(?:19|20)\d{2}\b", raw) if key in {"starts_on", "period", "first_period", "last_period"} else re.findall(r"\d+(?:\.\d+)?", raw)
        for token in tokens:
            try:
                found.add(Decimal(token))
            except InvalidOperation:
                pass
    return found


def numeric_claims_supported(answer: str, evidence: dict) -> bool:
    allowed = _numeric_values(evidence)
    evidence_dates = _evidence_dates(evidence)
    answer_dates = ISO_DATE.findall(answer)
    if any(date not in evidence_dates for date in answer_dates):
        return False
    # Keep the year available for period checks, but don't treat a date's
    # month and day as separate economic claims.
    clean_answer = ISO_DATE.sub(lambda match: match.group()[:4], answer)
    clean_answer = re.sub(r"\[S\d+\]", "", clean_answer, flags=re.IGNORECASE)
    clean_answer = re.sub(r"\b[1-4](?:er|e|eme|ème|ᵉ)?\s+trimestre\b", "trimestre", clean_answer,
                          flags=re.IGNORECASE)
    clean_answer = re.sub(r"\btrimestre\s+[1-4]\b", "trimestre", clean_answer,
                          flags=re.IGNORECASE)
    clean_answer = re.sub(r"\b(?:row|ligne)\s*\d+\b", "row", clean_answer,
                          flags=re.IGNORECASE)
    observations = evidence.get("observations", [])
    matches = list(NUMBER.finditer(clean_answer))
    for match in matches:
        token = match.group()
        compact = token.replace("\u202f", "").replace("\u00a0", "").replace(" ", "")
        # A single comma or dot is treated as a decimal separator; grouped
        # thousands with spaces are normalized above.
        if compact.count(",") > 1 or compact.count(".") > 1:
            continue
        compact = compact.replace(",", ".")
        try:
            number = Decimal(compact)
        except InvalidOperation:
            return False
        if number not in allowed:
            return False
        if observations and not (number == number.to_integral_value() and 1900 <= number <= 2100):
            measured = []
            for row in observations:
                try:
                    if Decimal(str(row.get("value"))) == number:
                        measured.append(row)
                except InvalidOperation:
                    continue
            if measured:
                context = normalize_context(clean_answer[max(0, match.start() - 100):match.end() + 100])
                named = [row for row in observations
                         if row.get("entity_label") and normalize_context(str(row["entity_label"])) in context]
                if named and not any(row in measured for row in named):
                    return False
                known_entities = [normalize_context(str(label)) for label in evidence.get("entity_universe", []) if label]
                mentioned_entities = [label for label in known_entities if label in context]
                if mentioned_entities and not any(normalize_context(str(row.get("entity_label", ""))) in mentioned_entities
                                                  for row in measured):
                    return False
                years = set(re.findall(r"\b(?:19|20)\d{2}\b", context))
                if years and not any(str(row.get("starts_on", ""))[:4] in years for row in measured):
                    return False
                units = {normalize_context(str(row.get("unit", ""))) for row in measured if row.get("unit")}
                other_units = {normalize_context(str(row.get("unit", ""))) for row in observations
                               if row.get("unit") and normalize_context(str(row.get("unit", ""))) not in units}
                if any(unit and unit in context for unit in other_units):
                    return False
    return True


def normalize_context(value: str) -> str:
    import unicodedata
    return " ".join("".join(char for char in unicodedata.normalize("NFKD", value.casefold())
                            if not unicodedata.combining(char)).split())


def evidence_fingerprint(evidence: dict) -> str:
    return json.dumps(evidence, ensure_ascii=False, sort_keys=True, default=str)
