"""Run the assessment flow against a DVC-restored snapshot."""

import argparse
import os
from pathlib import Path

os.environ["MLFLOW_DISABLE_TELEMETRY"] = "1"
os.environ["DO_NOT_TRACK"] = "true"
os.environ["PREFECT_SERVER_ANALYTICS_ENABLED"] = "false"

from app.mlops.workflow import ROOT, assessment_flow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "mlops" / "observations.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "mlops" / "assessment.json")
    parser.add_argument("--policy", type=Path, default=ROOT / "configs" / "jalon_07_ml.json")
    args = parser.parse_args()
    proxy_names = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")
    saved_proxies = {name: os.environ.pop(name) for name in proxy_names if name in os.environ}
    try:
        print(assessment_flow(args.input, args.output, args.policy))
    finally:
        os.environ.update(saved_proxies)


if __name__ == "__main__":
    main()
