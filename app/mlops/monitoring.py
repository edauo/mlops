"""Label-free input-distribution monitoring; it does not claim model accuracy."""

from __future__ import annotations

import math
from bisect import bisect_right
from statistics import mean, median
from typing import Sequence


def population_stability_index(
    reference: Sequence[float], current: Sequence[float], *, bins: int = 10,
    alert_threshold: float = 0.2,
) -> dict[str, float | int | bool]:
    """Compare numeric input distributions using reference-quantile PSI bins.

    This is an input drift indicator only. Without delayed ground-truth labels it
    cannot be interpreted as degradation in forecast quality.
    """
    if len(reference) < 2 or len(current) < 2:
        raise ValueError("reference and current windows each need at least two values")
    if bins < 2 or alert_threshold <= 0:
        raise ValueError("bins must be >=2 and alert_threshold must be positive")
    ref, cur = [float(value) for value in reference], [float(value) for value in current]
    if any(not math.isfinite(value) for value in ref + cur):
        raise ValueError("monitoring values must be finite")
    ordered = sorted(ref)
    edges = sorted({
        ordered[min(len(ordered) - 1, max(0, round(index * len(ordered) / bins)))]
        for index in range(1, bins)
    })
    ref_counts = [0] * (len(edges) + 1)
    cur_counts = [0] * (len(edges) + 1)
    for value in ref:
        ref_counts[bisect_right(edges, value)] += 1
    for value in cur:
        cur_counts[bisect_right(edges, value)] += 1
    psi = 0.0
    for ref_count, cur_count in zip(ref_counts, cur_counts, strict=True):
        expected = max(ref_count / len(ref), 1e-6)
        observed = max(cur_count / len(cur), 1e-6)
        psi += (observed - expected) * math.log(observed / expected)
    return {
        "reference_count": len(ref), "current_count": len(cur),
        "reference_mean": mean(ref), "current_mean": mean(cur),
        "reference_median": median(ref), "current_median": median(cur),
        "psi": psi, "alert_threshold": alert_threshold, "drift_alert": psi >= alert_threshold,
    }
