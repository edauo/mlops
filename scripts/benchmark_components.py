"""Local micro-benchmarks; finance inputs are synthetic and used only for timing."""

import argparse
import asyncio
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.assistant.llm import check_provider
from app.assistant.rag import retrieve
from app.assistant.service import answer
from app.config import Settings
from app.finance import FinanceAssumptions, ScenarioRequest, run_scenarios


def summary(label: str, samples: list[float]) -> None:
    ordered = sorted(samples)
    p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
    print(f"{label}: n={len(samples)} p50_ms={statistics.median(samples):.3f} "
          f"p95_ms={p95:.3f} max_ms={max(samples):.3f}")


def measure(call, repetitions: int) -> list[float]:
    results = []
    for _ in range(repetitions):
        started = time.perf_counter()
        call()
        results.append((time.perf_counter() - started) * 1000)
    return results


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-llm", action="store_true")
    parser.add_argument("--repetitions", type=int, default=30)
    args = parser.parse_args()
    settings = Settings()
    request = ScenarioRequest(assumptions=FinanceAssumptions(
        initial_investment=50000, sale_price=100, monthly_units=100, fixed_costs=5000,
        variable_cost_per_unit=40, horizon_months=12,
    ))
    summary("finance_simulation_synthetic_inputs", measure(lambda: run_scenarios(request), args.repetitions))
    summary("rag_official_index", measure(lambda: retrieve("entreprises déclarantes CNSS 2022"), args.repetitions))
    if args.live_llm:
        if not await asyncio.to_thread(check_provider, settings):
            print("assistant_live_llm: unavailable")
            return
        started = time.perf_counter()
        result = await answer("Explique la publication CNSS sur les entreprises déclarantes.",
                              [], settings)
        elapsed = (time.perf_counter() - started) * 1000
        print(f"assistant_live_llm: elapsed_ms={elapsed:.1f} provider={result['provider']} "
              f"tool={result['tool']} sources={len(result['sources'])}")


if __name__ == "__main__":
    asyncio.run(main())
