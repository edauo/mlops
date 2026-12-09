"""Prepare leakage-safe tabular views for optional TP5/TP6 AutoML comparisons."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from app.ml_contract import GOLD_FACT_SHA256, validate_calendar
from app.ml_contract.core import sha256_file


def prepare_chronological_splits(
    dataset_path: str | Path, manifest_path: str | Path, output_dir: str | Path, *,
    allowed_data_root: str | Path | None = None, validation_fraction: float = 0.2,
    test_fraction: float = 0.2, minimum_partition_size: int = 5,
) -> dict[str, Any]:
    """Validate a Gold-derived supervised table and write ordered train/val/test CSVs.

    This is preparation only. It never fits a model and refuses non-data.gov.ma
    provenance, mismatched Gold/dataset hashes, shuffled dates, and future features.
    """
    dataset, manifest_file, output = Path(dataset_path), Path(manifest_path), Path(output_dir)
    data_root = Path(allowed_data_root) if allowed_data_root else Path(__file__).resolve().parents[2] / "data" / "ml"
    resolved_data, resolved_root = dataset.resolve(), data_root.resolve()
    if resolved_root not in resolved_data.parents:
        raise ValueError("AutoML input must be a DVC-managed dataset under data/ml")
    if not dataset.is_file() or not manifest_file.is_file():
        raise FileNotFoundError("dataset or provenance manifest not found")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if manifest.get("source_provider") != "data.gov.ma":
        raise ValueError("only data.gov.ma-derived economic datasets are allowed")
    if manifest.get("gold_sha256") != GOLD_FACT_SHA256:
        raise ValueError("certified Gold SHA-256 mismatch")
    actual_sha = sha256_file(dataset)
    if manifest.get("dataset_sha256") != actual_sha:
        raise ValueError("derived dataset SHA-256 mismatch")

    period_col, target_col = manifest.get("period_column"), manifest.get("target_column")
    feature_cols, frequency = manifest.get("feature_columns"), manifest.get("frequency")
    if (not isinstance(period_col, str) or not isinstance(target_col, str)
            or not isinstance(feature_cols, list) or not feature_cols
            or frequency not in {"monthly", "quarterly", "annual"}):
        raise ValueError("manifest must declare period, target, features, and frequency")
    if not all(isinstance(name, str) and name for name in feature_cols):
        raise ValueError("feature column names must be non-empty strings")
    if len(set([period_col, target_col, *feature_cols])) != 2 + len(feature_cols):
        raise ValueError("period, target, and feature columns must be distinct")
    if (not 0 < validation_fraction < 0.5 or not 0 < test_fraction < 0.5
            or validation_fraction + test_fraction >= 0.8 or minimum_partition_size < 2):
        raise ValueError("invalid chronological split fractions or partition minimum")
    forbidden = ("future", "target_t+", "label", "outcome_after")
    if any(token in name.lower() for name in feature_cols for token in forbidden):
        raise ValueError("future or label-derived features are forbidden")

    with dataset.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = list(reader.fieldnames or [])
        required = [period_col, target_col, *feature_cols]
        if len(columns) != len(set(columns)) or any(name not in columns for name in required):
            raise ValueError("dataset schema does not match manifest")
        rows = list(reader)
    if len(rows) < 3 * minimum_partition_size:
        raise ValueError("too few rows for nontrivial chronological train/validation/test partitions")
    periods = [row[period_col].strip() for row in rows]
    validate_calendar(periods, frequency)
    for row in rows:
        for name in [target_col, *feature_cols]:
            try:
                value = float(row[name])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"non-numeric target/feature value in {name}") from exc
            if not math.isfinite(value):
                raise ValueError(f"non-finite target/feature value in {name}")

    val_size = max(minimum_partition_size, int(len(rows) * validation_fraction))
    test_size = max(minimum_partition_size, int(len(rows) * test_fraction))
    train_size = len(rows) - val_size - test_size
    if train_size < minimum_partition_size:
        raise ValueError("fractions leave too few observations for training")
    partitions = {
        "train": rows[:train_size],
        "validation": rows[train_size:train_size + val_size],
        "test": rows[train_size + val_size:],
    }
    output.mkdir(parents=True, exist_ok=True)
    for name, partition in partitions.items():
        with (output / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns)
            writer.writeheader()
            writer.writerows(partition)
    report = {
        "schema_version": "1.0", "source_provider": "data.gov.ma",
        "gold_sha256": GOLD_FACT_SHA256, "dataset_sha256": actual_sha,
        "frequency": frequency, "period_column": period_col, "target_column": target_col,
        "feature_columns": feature_cols,
        "partitions": {
            name: {"rows": len(partition), "start": partition[0][period_col], "end": partition[-1][period_col]}
            for name, partition in partitions.items()
        },
        "split_policy": "ordered_chronological_no_shuffle",
        "training_performed": False,
    }
    report_path = output / "split_manifest.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["split_manifest_sha256"] = hashlib.sha256(report_path.read_bytes()).hexdigest()
    return report
