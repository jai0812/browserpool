"""Save the small simulated examples that the demand and surge figures show.

Uses development data only. The surge replay reads forecasts saved by the sensitivity run.
"""

import json
from collections.abc import Mapping
from pathlib import Path

import numpy as np

from browserpool.config import load_scenario
from browserpool.controller.specs import PointSpec, TargetTrackingSpec, build_policy
from browserpool.evaluation.tapes import load_or_build, request_for
from browserpool.evaluation.window import cut_platform, cut_trace
from browserpool.schemas import Decision, Observation, Policy
from browserpool.simulator.engine import Engine
from browserpool.traces.generate import generate

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs" / "reports" / "data"
SCENARIOS = ROOT / "configs" / "scenarios"
MINUTE = 60_000_000
SHOWN = (
    "w02-seasonal",
    "w03-scheduled-batches",
    "w04-random-pulses",
    "w06-clustered-bursts",
    "w10-quiet-hours",
    "w14-combined",
)
SEED, DAYS = 31, (28.0, 35.0)


class Watched:
    """Pass decisions through unchanged and note how many browsers were ready."""

    def __init__(self, policy: Policy) -> None:
        self.policy = policy
        self.ready: list[tuple[int, int]] = []

    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        ready = sum(p.ready for p in observation.profiles.values())
        self.ready.append((observation.now_us, ready))
        return self.policy.decide(observation)


def demand() -> None:
    counts = {}
    for name in SHOWN:
        trace = generate(load_scenario(SCENARIOS / f"{name}.yaml"), 11)
        # Local midnight on Tuesday 3 March in New York is 05:00 UTC, day 29.
        start = (29 * 24 + 5) * 60 * MINUTE
        edges = start + np.arange(289) * 5 * MINUTE
        counts[name] = np.histogram(trace.arrival_us, edges)[0].tolist()
    (DATA / "demand.json").write_text(json.dumps({"seed": 11, "counts": counts}) + "\n")


def surge() -> None:
    path = SCENARIOS / "w04-random-pulses.yaml"
    scenario = load_scenario(path)
    trace = cut_trace(generate(scenario, SEED), *DAYS)
    config = cut_platform(scenario, *DAYS)
    settings = ROOT / "configs" / "forecast-settings.yaml"
    predictive = PointSpec(model="tree_poisson", safety=1.0)
    tape = load_or_build(
        request_for(predictive, path, SEED, DAYS, settings), ROOT / "artifacts" / "tapes"
    )
    # The settings frozen in Phase 4 for this scenario.
    policies = {
        "conventional": build_policy(
            TargetTrackingSpec(half_life_s=60, safety=2.5, buffer=0), 15, None, None
        ),
        "predictive": build_policy(predictive, 15, None, tape),
    }
    ready = {}
    times: list[int] = []
    for name, policy in policies.items():
        watched = Watched(policy)
        Engine(trace, config, watched).run()
        times = [t for t, _ in watched.ready]
        ready[name] = [n for _, n in watched.ready]
    arrivals = np.histogram(trace.arrival_us, [*times, times[-1] + 15_000_000])[0]
    # The first surge that follows at least an hour of replay.
    first = next(i for i in range(240, len(arrivals)) if arrivals[i : i + 4].sum() > 80)
    window = slice(first - 20, first + 80)
    data = {
        "seed": SEED,
        "minutes": [(t - times[window][0]) / MINUTE for t in times[window]],
        "arrivals": arrivals[window].tolist(),
        **{name: values[window] for name, values in ready.items()},
    }
    (DATA / "surge.json").write_text(json.dumps(data) + "\n")


if __name__ == "__main__":
    demand()
    surge()
