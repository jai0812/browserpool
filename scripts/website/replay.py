"""Record every browser's state during one surge and one ordinary hour, for the website.

Development data only (seed 31, days 28 to 35), with the settings frozen in Phase 4. The surge
is the first one after an hour of replay, not the best-looking one.
"""

import json
from collections.abc import Mapping
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from browserpool.config import to_us
from browserpool.controller.forecast import ForecastTape
from browserpool.controller.predictive import PredictivePolicy
from browserpool.controller.specs import POLICY_SPEC
from browserpool.evaluation.runs import RunRequest, execute
from browserpool.schemas import NEVER, Decision, Observation, Policy
from browserpool.simulator.engine import Engine

ROOT = Path(__file__).resolve().parents[2]
SEED, DAYS = 31, (28.0, 35.0)
STEP_S = 15
LENGTH = 100
SCENES = ("w04-random-pulses", "w02-seasonal")
ROLES = ("conventional", "predictive")


class Recorder:
    """Note the pool at every decision and pass the decision through unchanged."""

    def __init__(self) -> None:
        self.rows: list[tuple[float, ...]] = []
        self.policy: Policy | None = None
        self.engine: Engine | None = None

    def watch(
        self, policy: Policy, predictive: PredictivePolicy | None, tape: ForecastTape | None
    ) -> Policy:
        self.policy = policy
        return self

    def attach(self, engine: Engine) -> None:
        self.engine = engine

    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        assert self.policy is not None  # noqa: S101
        assert self.engine is not None  # noqa: S101
        seen = observation.profiles.values()
        cost = self.engine.ledger.usage(observation.now_us).cost_usd(
            self.engine.config.costs, self.engine.profiles
        )
        self.rows.append(
            (
                sum(len(p.boot_ages_us) for p in seen),
                sum(p.ready for p in seen),
                sum(p.busy for p in seen),
                sum(p.terminating for p in seen),
                sum(p.queued for p in seen),
                cost["ready"],
            )
        )
        return self.policy.decide(observation)


def replay(job: tuple[str, str]) -> dict[str, list[float]]:
    scenario, role = job
    frozen = yaml.safe_load((ROOT / "configs" / "final-policies.yaml").read_text())["scenarios"]
    kind = frozen[scenario][role]
    policy: dict[str, Any] = {"kind": kind, **frozen[scenario]["policies"][kind]}
    recorder = Recorder()
    run = execute(
        RunRequest(
            ROOT / "configs" / "scenarios" / f"{scenario}.yaml",
            SEED,
            DAYS,
            (0, 28),
            POLICY_SPEC.validate_python(policy),
            ROOT / "configs" / "forecast-settings.yaml",
            ROOT / "artifacts" / "tapes",
        ),
        recorder,
    )
    ticks = len(recorder.rows)
    edges = np.arange(ticks + 1) * to_us(STEP_S)
    arrival, ready = run.trace.arrival_us, run.result.ready_us
    late = (ready == NEVER) | (ready - arrival > to_us(1))
    names = ("starting", "ready", "busy", "cleaning", "waiting", "idle_usd")
    found: dict[str, Any] = {n: [float(r[i]) for r in recorder.rows] for i, n in enumerate(names)}
    found["arrivals"] = np.histogram(arrival, edges)[0].tolist()
    found["late"] = np.histogram(arrival[late], edges)[0].tolist()
    return found


def main() -> None:
    jobs = [(scene, role) for scene in SCENES for role in ROLES]
    with ProcessPoolExecutor(4) as pool:
        results = dict(zip(jobs, pool.map(replay, jobs), strict=True))
    scenes = {}
    for scene in SCENES:
        sides = {role: results[scene, role] for role in ROLES}
        arrivals = sides["conventional"]["arrivals"]
        if arrivals != sides["predictive"]["arrivals"]:
            raise ValueError("both policies must face the same demand")
        if scene == "w04-random-pulses":
            first = next(i for i in range(240, len(arrivals)) if sum(arrivals[i : i + 4]) > 80)
            start = first - 12
        else:
            # Noon in New York on the second day.
            start = (24 + 17) * 240
        window = slice(start, start + LENGTH)
        out: dict[str, Any] = {"arrivals": arrivals[window]}
        for role in ROLES:
            side = {k: v[window] for k, v in sides[role].items() if k != "arrivals"}
            idle = side.pop("idle_usd")
            out[role] = {k: [int(n) for n in v] for k, v in side.items()}
            out[role]["idle_usd"] = [round(v - idle[0], 5) for v in idle]
        scenes[scene] = out
    data = {"seed": SEED, "step_s": STEP_S, "scenes": scenes}
    (ROOT / "website" / "replay.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
