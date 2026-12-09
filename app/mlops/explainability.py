"""Model-family-specific explanations for honest out-of-sample interpretation."""

from __future__ import annotations

import math
import random
from statistics import mean, pstdev
from typing import Callable, Sequence


def ridge_coefficients(estimator: object, feature_names: Sequence[str]) -> dict:
    """Return global Ridge coefficients in the estimator's fitted feature space."""
    coefficients = getattr(estimator, "coef_", None)
    intercept = getattr(estimator, "intercept_", None)
    if coefficients is None or intercept is None:
        raise TypeError("estimator must be a fitted single-output linear model")
    values = [float(value) for value in coefficients]
    if len(values) != len(feature_names) or any(not math.isfinite(v) for v in values):
        raise ValueError("feature names and finite fitted coefficients must align")
    if isinstance(intercept, (list, tuple)):
        if len(intercept) != 1:
            raise ValueError("multi-output explanations are not supported")
        intercept = intercept[0]
    return {
        "method": "linear_coefficients",
        "intercept": float(intercept),
        "feature_space": "as_fitted; coefficients are not causal effects",
        "features": [
            {"feature": name, "coefficient": coefficient}
            for name, coefficient in zip(feature_names, values, strict=True)
        ],
    }


def permutation_importance_mae(
    predict: Callable[[Sequence[Sequence[float]]], Sequence[float]],
    features: Sequence[Sequence[float]], target: Sequence[float],
    feature_names: Sequence[str], *, repeats: int = 20, seed: int = 20261208,
) -> dict:
    """Estimate importance by MAE increase after independently shuffling each feature.

    Call only with a held-out chronological fold. Correlated lags can share or hide
    importance; this is predictive sensitivity, not causal attribution.
    """
    if not features or len(features) != len(target) or repeats < 2:
        raise ValueError("features/target must be non-empty and repeats must be >=2")
    width = len(feature_names)
    if width == 0 or any(len(row) != width for row in features):
        raise ValueError("feature rows must match feature_names")
    if any(not math.isfinite(float(value)) for row in features for value in row):
        raise ValueError("feature values must be finite")
    truth = [float(value) for value in target]
    if any(not math.isfinite(value) for value in truth):
        raise ValueError("target values must be finite")

    def mae(values: Sequence[float]) -> float:
        if len(values) != len(truth):
            raise ValueError("predictor output must match target length")
        return mean(abs(actual - float(predicted)) for actual, predicted in zip(truth, values, strict=True))

    baseline = mae(predict(features))
    rng = random.Random(seed)
    results = []
    for column, name in enumerate(feature_names):
        deltas = []
        for _ in range(repeats):
            shuffled = [list(row) for row in features]
            values = [row[column] for row in shuffled]
            rng.shuffle(values)
            for row, value in zip(shuffled, values, strict=True):
                row[column] = value
            deltas.append(mae(predict(shuffled)) - baseline)
        results.append({
            "feature": name, "mae_increase_mean": mean(deltas),
            "mae_increase_std": pstdev(deltas),
        })
    return {
        "method": "permutation_importance_mae", "baseline_mae": baseline,
        "seed": seed, "repeats": repeats,
        "data_scope": "held_out_chronological_fold_required",
        "interpretation_limit": "predictive sensitivity; correlated features can mask or share importance; not causal",
        "features": sorted(results, key=lambda row: row["mae_increase_mean"], reverse=True),
    }
