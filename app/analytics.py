from datetime import date
from decimal import Decimal


def temporal_metrics(first: Decimal, last: Decimal, start: date, end: date, grain: str) -> dict:
    if end <= start:
        return {"absolute": None, "relative_pct": None, "cagr_pct": None}
    years = end.year - start.year
    annual = grain == "year" and (start.month, start.day) == (end.month, end.day)
    return {
        "absolute": last - first,
        "relative_pct": (last - first) / first * 100 if first != 0 else None,
        "cagr_pct": ((last / first) ** (Decimal(1) / years) - 1) * 100
        if annual and years > 0 and first > 0 and last > 0 else None,
    }


def missing_periods(dates: list[date], grain: str) -> list[date]:
    if len(dates) < 2:
        return []
    step = {"year": 12, "quarter": 3, "month": 1}[grain]
    first, last = dates[0], dates[-1]
    offsets = range(first.year * 12 + first.month - 1, last.year * 12 + last.month, step)
    available = set(dates)
    return [day for offset in offsets if (day := date(offset // 12, offset % 12 + 1, 1)) not in available]


def comparison(entities: list[str], criteria: list, grid: dict) -> dict:
    """Transform complete criteria to a relative scale and retain source rows."""
    details, reasons = [], []
    active = [criterion for criterion in criteria if criterion.weight > 0]
    total_weight = sum(criterion.weight for criterion in active)
    if len(active) < 2:
        reasons.append("Deux indicateurs distincts à poids positif sont nécessaires.")
    for criterion in criteria:
        data = [grid.get((criterion.indicator, entity)) for entity in entities]
        observed = [row for row in data if row and row["status"] == "observed" and row["value"] is not None]
        complete = len(observed) == len(entities)
        signatures = {(row["unit"], row["source_resource_id"], row["dataset_version_id"]) for row in observed}
        usable = complete and len(signatures) == 1
        if criterion.weight > 0 and not usable:
            reasons.append(f"Couverture incomplète ou incompatible pour {criterion.indicator}.")
        values = [row["value"] for row in observed] if usable else []
        low, high = (min(values), max(values)) if usable else (None, None)
        weight = criterion.weight / total_weight if total_weight else 0
        for entity, row in zip(entities, data, strict=True):
            scaled = None
            if usable and low == high:
                scaled = 50.0
            elif usable:
                fraction = float((row["value"] - low) / (high - low))
                scaled = 100 * (fraction if criterion.direction == "max" else 1 - fraction)
            details.append({
                "entity": entity, "indicator": criterion.indicator, "direction": criterion.direction,
                "weight_input": criterion.weight, "weight": weight, "observation": row, "normalized": scaled,
                "constant": usable and low == high,
                "contribution": scaled * weight if scaled is not None else None,
            })
    if reasons:
        for detail in details:
            detail.update(normalized=None, contribution=None)
        return {"status": "descriptive", "reasons": reasons, "criteria_used": 0, "ranking": [], "details": details}
    scores = {entity: 0.0 for entity in entities}
    for detail in details:
        scores[detail["entity"]] += detail["contribution"] or 0
    ordered = sorted(((entity, round(value, 8)) for entity, value in scores.items()), key=lambda pair: (-pair[1], pair[0]))
    ranking = []
    last_score = None
    for index, (entity, value) in enumerate(ordered, 1):
        rank = ranking[-1]["rank"] if last_score == value else index
        ranking.append({"entity": entity, "score": value, "rank": rank})
        last_score = value
    return {"status": "scored", "reasons": [], "criteria_used": len(active), "ranking": ranking, "details": details}


def sensitivity(entities: list[str], criteria: list, grid: dict) -> dict:
    base = comparison(entities, criteria, grid)
    scenarios = []
    if base["status"] == "scored":
        base_ranks = {row["entity"]: row["rank"] for row in base["ranking"]}
        for criterion in criteria:
            if criterion.weight <= 0:
                continue
            for delta in (-0.2, 0.2):
                weights = [item.model_copy(update={"weight": item.weight * (1 + delta)})
                           if item.indicator == criterion.indicator else item for item in criteria]
                ranking = comparison(entities, weights, grid)["ranking"]
                scenarios.append({"indicator": criterion.indicator, "delta_pct": round(delta * 100),
                                  "weights": {item.indicator: item.weight for item in weights},
                                  "ranking": ranking, "changed": any(row["rank"] != base_ranks[row["entity"]] for row in ranking)})
    return {"base": base, "scenarios": scenarios, "unstable": any(case["changed"] for case in scenarios)}
