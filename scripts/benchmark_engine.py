"""Measure trace generation and engine speed, to size experiments before running them.

Each case runs in its own process so that peak memory belongs to that case alone.
"""

import json
import multiprocessing as mp
import platform
import resource
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from browserpool.config import load_scenario
from browserpool.controller.cold import ColdStartPolicy
from browserpool.schemas import Decision, Observation, Policy
from browserpool.simulator.engine import Engine
from browserpool.traces.generate import generate

SCENARIO = Path(__file__).parents[1] / "configs" / "scenarios" / "w02-seasonal.yaml"
WORKERS = 6


class TopUp:
    """Keep a fixed number of browsers ready or starting."""

    def __init__(self, target: int) -> None:
        self.target = target

    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        return {
            name: Decision(launch=max(0, self.target - p.ready - len(p.boot_ages_us)))
            for name, p in observation.profiles.items()
        }


def measure(case: tuple[str, float, float, int]) -> dict[str, Any]:
    kind, rate, days, warm = case
    scenario = load_scenario(SCENARIO)
    arrivals = scenario.trace.arrivals.model_copy(update={"base_rate_per_s": rate})
    config = scenario.trace.model_copy(update={"arrivals": arrivals, "horizon_days": days})
    scenario = scenario.model_copy(update={"trace": config})

    begin = time.perf_counter()
    trace = generate(scenario, 11)
    generated = time.perf_counter() - begin
    result: dict[str, Any] = {
        "case": f"{kind} rate={rate} days={days} warm={warm}",
        "requests": len(trace),
        "generate_s": round(generated, 3),
    }
    if kind == "replay":
        policy: Policy = TopUp(warm) if warm else ColdStartPolicy()
        begin = time.perf_counter()
        run = Engine(trace, scenario.simulator, policy).run()
        elapsed = time.perf_counter() - begin
        result |= {
            "replay_s": round(elapsed, 3),
            "events_per_s": round(run.events / elapsed),
            "requests_per_s": round(len(trace) / elapsed),
        }
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["peak_mb"] = round(peak / (1e6 if sys.platform == "darwin" else 1e3))
    return result


def main() -> None:
    print(json.dumps({"machine": platform.machine(), "python": platform.python_version()}))
    context = mp.get_context("spawn")
    for case in [
        ("generate", 1.0, 56.0, 0),
        ("replay", 1.0, 1.0, 0),
        ("replay", 1.0, 1.0, 60),
        ("replay", 0.2, 11.0, 0),
        ("replay", 1.0, 11.0, 60),
    ]:
        with context.Pool(1) as pool:
            print(json.dumps(pool.apply(measure, (case,))))

    # Several replays at once, as an experiment would run them.
    with context.Pool(WORKERS) as pool:
        together = pool.map(measure, [("replay", 1.0, 1.0, 60)] * WORKERS, chunksize=1)
    rates = [r["requests_per_s"] for r in together]
    print(json.dumps({"case": f"{WORKERS} at once", "requests_per_s_total": sum(rates)}))


if __name__ == "__main__":
    main()
