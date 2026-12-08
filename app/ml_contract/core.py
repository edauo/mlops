"""Stable identities, verified streaming Gold access and temporal evaluation helpers."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, Mapping, Sequence

GOLD_FACT_SHA256 = "3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24"
GOLD_KEYS_SHA256 = "155ecd6a9c21cd84831128372f435a0d8d023215c5aab3a6bbfe60e3d885d638"
GOLD_DVC_DIRECTORY_MD5 = "179edad9d1eb67091c624cf3aa2f1464.dir"
FACT_COLUMNS = (
    "fact_key", "domain", "grain_key", "period_key", "indicator_key", "source_key",
    "geography_key", "sector_key", "category_key", "value", "value_raw", "unit",
    "source_row", "source_locator",
)
SERIES_ID_FIELDS = (
    "indicator", "frequency", "unit", "geography", "sector", "category", "base",
    "seasonal_adjustment", "semantic_type", "source_definition",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def series_id(semantic_dimensions: Mapping[str, object]) -> str:
    """Return a stable SHA-256 ID from normalized semantic dimensions.

    Missing required dimensions are explicit nulls; callers must not infer them.
    """
    canonical = {key: semantic_dimensions.get(key) for key in SERIES_ID_FIELDS}
    payload = json.dumps(canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class GoldSnapshot:
    """Read-only, hash-verified access to the certified Gold CSV snapshot."""

    def __init__(self, root: str | Path, expected_fact_sha256: str = GOLD_FACT_SHA256) -> None:
        self.root = Path(root)
        self.fact_path = self.root / "build" / "fact_observation.csv"
        if not self.fact_path.is_file():
            raise FileNotFoundError(f"Gold facts not found: {self.fact_path}")
        actual = sha256_file(self.fact_path)
        if actual != expected_fact_sha256:
            raise ValueError(f"Gold SHA-256 mismatch: {actual} != {expected_fact_sha256}")
        self.sha256 = actual

    def iter_facts(self) -> Iterator[dict[str, str]]:
        with self.fact_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if tuple(reader.fieldnames or ()) != FACT_COLUMNS:
                raise ValueError(f"Unexpected Gold fact schema: {reader.fieldnames}")
            for row_number, row in enumerate(reader, start=2):
                if None in row or any(row.get(key) is None for key in FACT_COLUMNS):
                    raise ValueError(f"Malformed Gold fact row {row_number}")
                if not row["value"].strip() or not row["unit"].strip():
                    raise ValueError(f"Gold fact missing value/unit at row {row_number}")
                yield row


@dataclass(frozen=True)
class ForecastFold:
    origin: str
    train_periods: tuple[str, ...]
    test_periods: tuple[str, ...]


def expanding_folds(
    periods: Sequence[str], *, initial_train_size: int, horizon: int, step: int | None = None,
    max_folds: int | None = None,
) -> tuple[ForecastFold, ...]:
    """Create expanding-window folds; periods must already be canonical and ordered."""
    if len(periods) != len(set(periods)):
        raise ValueError("Duplicate periods are not allowed")
    if tuple(periods) != tuple(sorted(periods)):
        raise ValueError("Periods must be in ascending canonical order")
    if initial_train_size < 2 or horizon < 1:
        raise ValueError("initial_train_size must be >=2 and horizon >=1")
    stride = horizon if step is None else step
    if stride < 1:
        raise ValueError("step must be >=1")
    folds = []
    end = initial_train_size
    while end + horizon <= len(periods):
        train, test = tuple(periods[:end]), tuple(periods[end:end + horizon])
        folds.append(ForecastFold(origin=test[0], train_periods=train, test_periods=test))
        end += stride
    if max_folds is not None:
        folds = folds[-max_folds:]
    return tuple(folds)


def validate_calendar(periods: Sequence[str], frequency: str) -> tuple[str, ...]:
    """Reject duplicates, malformed keys, and missing monthly/quarterly/annual periods."""
    allowed = {"monthly", "quarterly", "annual"}
    if frequency not in allowed:
        raise ValueError(f"Unsupported calendar frequency: {frequency}")
    if len(periods) != len(set(periods)):
        raise ValueError("Duplicate periods are not allowed")
    ordered = tuple(periods)
    if ordered != tuple(sorted(ordered)):
        raise ValueError("Periods must be in ascending order")
    parsed: list[tuple[int, int]] = []
    for period in ordered:
        try:
            if frequency == "monthly" and len(period) == 7 and period[4] == "-":
                year, part = int(period[:4]), int(period[5:7])
                if not 1 <= part <= 12:
                    raise ValueError
            elif frequency == "quarterly" and len(period) == 6 and period[4:5].upper() == "Q":
                year, part = int(period[:4]), int(period[5:6])
                if not 1 <= part <= 4:
                    raise ValueError
            elif frequency == "annual" and len(period) == 4:
                year, part = int(period), 1
            else:
                raise ValueError
        except ValueError as exc:
            raise ValueError(f"Invalid {frequency} period key: {period}") from exc
        parsed.append((year, part))
    for previous, current in zip(parsed, parsed[1:]):
        expected = (previous[0] + 1, 1) if previous[1] == (12 if frequency == "monthly" else 4 if frequency == "quarterly" else 1) else (previous[0], previous[1] + 1)
        if current != expected:
            raise ValueError(f"Calendar gap or discontinuity between {previous} and {current}")
    return ordered


def assert_no_temporal_leakage(
    train_periods: Sequence[str], origin: str,
    feature_availability: Mapping[str, Sequence[str]],
) -> None:
    if not train_periods or max(train_periods) >= origin:
        raise ValueError("Training period must end strictly before forecast origin")
    for feature, available_dates in feature_availability.items():
        if any(date > origin for date in available_dates):
            raise ValueError(f"Feature {feature!r} is unavailable at forecast origin {origin}")
        if "future" in feature.lower() or "target_t+" in feature.lower():
            raise ValueError(f"Future-target feature is forbidden: {feature}")


def metric_bundle(actual: Sequence[float], predicted: Sequence[float], train: Sequence[float], *, seasonal_period: int = 1) -> dict[str, float | None]:
    if len(actual) != len(predicted) or not actual:
        raise ValueError("actual and predicted must have equal, nonzero length")
    errors = [float(a) - float(p) for a, p in zip(actual, predicted, strict=True)]
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
    if seasonal_period < 1:
        raise ValueError("seasonal_period must be >=1")
    scale_errors = [abs(float(train[i]) - float(train[i - seasonal_period])) for i in range(seasonal_period, len(train))]
    scale = sum(scale_errors) / len(scale_errors) if scale_errors else 0.0
    mase = mae / scale if scale > 0 else None
    return {"mae": mae, "rmse": rmse, "mase": mase}
