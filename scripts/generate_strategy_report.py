from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.config import load_service_config, load_settings
from app.service import LiquidityPoolService


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate rebalance plans for all configured pools."
    )
    parser.add_argument(
        "--output",
        default="data/sample-strategy-report.json",
        help="Path to the JSON report file to write.",
    )
    args = parser.parse_args()

    settings = load_settings()
    service = LiquidityPoolService(
        settings=settings, service_config=load_service_config(settings)
    )
    report = {
        "service": settings.service_name,
        "pool_count": len(service.service_config.pools_by_id),
        "plans": [
            service.get_rebalance_plan(pool_id)
            for pool_id in sorted(service.service_config.pools_by_id.keys())
        ],
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(output_path)


if __name__ == "__main__":
    main()
