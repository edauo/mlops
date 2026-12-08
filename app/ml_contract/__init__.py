"""Shared, dependency-light contracts for Beyond Numbers model worktrees."""

from .core import (
    GOLD_FACT_SHA256,
    ForecastFold,
    GoldSnapshot,
    assert_no_temporal_leakage,
    expanding_folds,
    metric_bundle,
    series_id,
    validate_calendar,
)

__all__ = [
    "GOLD_FACT_SHA256",
    "ForecastFold",
    "GoldSnapshot",
    "assert_no_temporal_leakage",
    "expanding_folds",
    "metric_bundle",
    "series_id",
    "validate_calendar",
]
