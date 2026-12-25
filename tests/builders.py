"""Small hand-written traces and platforms for tests."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import numpy as np

from browserpool.config import Constant, Profile, SimulatorConfig, to_us
from browserpool.controller.cold import ColdStartPolicy
from browserpool.controller.pool import PoolSettings
from browserpool.schemas import (
    NEVER,
    Decision,
    Disposition,
    Observation,
    Policy,
    ProfileObservation,
    SessionOutcome,
    Trace,
)
from browserpool.simulator.audit import Auditor
from browserpool.simulator.engine import Engine, RunResult


@dataclass(frozen=True)
class Request:
    at_s: float
    dwell_s: float = 60
    deadline_s: float = 1000
    cancel_s: float | None = None
    timeout_s: float = 10_000
    profile: str = "standard"


def make_trace(
    requests: list[Request], horizon_s: float = 1000, profiles: tuple[str, ...] = ("standard",)
) -> Trace:
    def times(get: Callable[[Request], float]) -> np.ndarray[tuple[int], np.dtype[np.int64]]:
        return np.array([to_us(get(r)) for r in requests], dtype=np.int64)

    return Trace(
        scenario_id="hand-written",
        seed=1,
        start=datetime(2026, 2, 2, tzinfo=UTC),
        horizon_us=to_us(horizon_s),
        profiles=profiles,
        tenants=("a",),
        arrival_us=times(lambda r: r.at_s),
        dwell_us=times(lambda r: r.dwell_s),
        deadline_us=times(lambda r: r.deadline_s),
        cancel_us=np.array(
            [NEVER if r.cancel_s is None else to_us(r.cancel_s) for r in requests], dtype=np.int64
        ),
        timeout_us=times(lambda r: r.timeout_s),
        profile=np.array([profiles.index(r.profile) for r in requests], dtype=np.int8),
        tenant=np.zeros(len(requests), dtype=np.int8),
    )


def make_profile(boot_s: float = 20, teardown_s: float = 10, **changes: Any) -> Profile:
    return Profile(
        boot=Constant(value_s=boot_s),
        teardown=Constant(value_s=teardown_s),
        **{"boot_failure_probability": 0.0, **changes},
    )


def make_config(profile: Profile | None = None, **changes: Any) -> SimulatorConfig:
    """A platform with fixed timings: 20 s boot, 10 s teardown and instant connection."""
    defaults: dict[str, Any] = {
        "profiles": {"standard": profile or make_profile()},
        "dispatch": Constant(value_s=0),
        "idle_ttl_s": None,
        "max_session_s": 10_000,
    }
    return SimulatorConfig(**{**defaults, **changes})


@dataclass
class ScriptedPolicy:
    """Return prepared decisions at given ticks, and remember every observation."""

    script: Mapping[float, Decision] = field(default_factory=dict)
    profile: str = "standard"
    seen: list[Observation] = field(default_factory=list)

    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        self.seen.append(observation)
        decision = self.script.get(observation.now_us / 1e6)
        return {} if decision is None else {self.profile: decision}


def run(
    trace: Trace, config: SimulatorConfig | None = None, policy: Policy | None = None
) -> RunResult:
    """Run with every invariant checked after every event."""
    engine = Engine(trace, config or make_config(), policy or ColdStartPolicy(), on_event=Auditor())
    return engine.run()


def warm(count: int = 1, at_s: float = 0) -> ScriptedPolicy:
    return ScriptedPolicy({at_s: Decision(launch=count, reason="test")})


def dispositions(result: RunResult) -> list[str]:
    return [Disposition(d).name for d in result.disposition]


def outcomes(result: RunResult) -> list[str]:
    return [SessionOutcome(o).name for o in result.outcome]


def ready_s(result: RunResult) -> list[float | None]:
    return [None if t == NEVER else t / 1e6 for t in result.ready_us.tolist()]


# --- asking a policy directly --------------------------------------------------------------

TICK = 15_000_000
SETTINGS = PoolSettings(interval_us=TICK, cooldown_us=4 * TICK)


def seen(
    ready: int = 0,
    boots: int = 0,
    queued: int = 0,
    arrivals: int | None = 0,
    completed: tuple[int, ...] = (),
    failures: int = 0,
    boot_age_us: int = 0,
    free: int = 1000,
) -> ProfileObservation:
    return ProfileObservation(
        ready=ready,
        busy=0,
        terminating=0,
        queued=queued,
        boot_ages_us=(boot_age_us,) * boots,
        arrivals_since_last=arrivals,
        boots_completed_us=completed,
        boot_failures_since_last=failures,
        free_slots=free,
    )


def ask(policy: Policy, tick: int, what: ProfileObservation) -> Decision:
    return policy.decide(Observation(tick * TICK, 100, {"standard": what}))["standard"]
