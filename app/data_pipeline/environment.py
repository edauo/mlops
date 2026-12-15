"""Run the six isolated environment-domain parsers without invoking Gold or DVC."""

import argparse
import json
from pathlib import Path

from app.data_pipeline.parsers import (
    assurances,
    demographie,
    education,
    energie,
    numerique,
    transport_logistique,
)

PARSERS = {
    "Assurances": assurances.build,
    "Demographie": demographie.build,
    "Education": education.build,
    "Energie": energie.build,
    "Numerique": numerique.build,
    "Transport_Logistique": transport_logistique.build,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", choices=["all", *PARSERS], default="all")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    selected = PARSERS.items() if args.domain == "all" else [(args.domain, PARSERS[args.domain])]
    results = [build(args.root) for _, build in selected]
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
