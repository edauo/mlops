"""Prepare chronological partitions for TP5/TP6 AutoML tools; never fits a model."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.mlops.automl_data import prepare_chronological_splits


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("work/mlops/automl-demo"))
    args = parser.parse_args()
    print(json.dumps(prepare_chronological_splits(args.dataset, args.manifest, args.output), indent=2))


if __name__ == "__main__":
    main()
