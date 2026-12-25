"""Compare the engine with independent answers that share none of its code."""

from dataclasses import replace
from heapq import heapify, heapreplace
from math import factorial
from typing import Any

import numpy as np
import pytest
from builders import make_config, make_profile, run

from browserpool.config import Exponential, Scenario, SimulatorConfig, Uniform
from browserpool.controller.cold import ColdStartPolicy
from browserpool.randomness import stream
from browserpool.schemas import Disposition, Trace
from browserpool.simulator.engine import Engine
from browserpool.traces.generate import generate


def demand(rate: float, mean_dwell_s: float, days: float, seed: int) -> Trace:
    """Poisson arrivals with exponential sessions, and clients who never give up."""
    scenario = Scenario.model_validate(
        {
            "scenario_id": "theory",
            "description": "theory",
            "trace": {
                "horizon_days": days,
                "arrivals": {"base_rate_per_s": rate},
                "cancellation": {"probability": 0},
                "deadline_s": 10_000_000,
                "requested_timeouts_s": [10_000_000],
            },
        }
    )
    trace = generate(scenario, seed)
    dwell = Exponential(mean_s=mean_dwell_s).sample_us(stream(seed, "theory"), len(trace))
    return replace(trace, dwell_us=dwell)


def pool(servers: int, boot_s: float, teardown_s: float, **changes: Any) -> SimulatorConfig:
    return make_config(
        make_profile(boot_s=boot_s, teardown_s=teardown_s),
        max_instances=servers,
        max_queue=10**9,
        launches_per_interval=10**9,
        max_emergency_boots=10**9,
        max_session_s=10_000_000,
        drain_s=100_000,
        **changes,
    )


@pytest.mark.parametrize("seed", range(4))
def test_every_ready_time_matches_an_exact_recursion(seed: int) -> None:
    """With a fixed boot time and first-come service, each ready time has a closed recursion.

    A request takes the slot that frees up earliest, boots, connects, runs and tears down.
    The match must be exact, to the microsecond, for every request.
    """
    boot, teardown, servers = 3_000_000, 1_000_000, 12
    trace = demand(rate=0.15, mean_dwell_s=60, days=0.5, seed=seed)
    config = pool(servers, 3, 1, dispatch=Uniform(low_s=0.05, high_s=0.05))
    result = run(trace, config)

    free = [0] * servers
    heapify(free)
    expected = []
    for arrival, dwell in zip(trace.arrival_us.tolist(), trace.dwell_us.tolist(), strict=True):
        ready = max(arrival, free[0]) + boot + 50_000
        heapreplace(free, ready + dwell + teardown)
        expected.append(ready)
    assert result.ready_us.tolist() == expected
    waited = result.ready_us - trace.arrival_us > boot + 50_000
    assert waited.mean() > 0.05  # The slots really were contended.


def erlang_c(servers: int, load: float) -> float:
    """Probability that an M/M/c arrival has to wait."""
    top = load**servers / factorial(servers) * servers / (servers - load)
    return top / (sum(load**k / factorial(k) for k in range(servers)) + top)


def test_waiting_matches_erlang_c() -> None:
    """With instant boots and cleanup, the pool is a textbook M/M/c queue."""
    servers, rate, mean_dwell = 10, 0.8, 10.0
    load = rate * mean_dwell
    probability = erlang_c(servers, load)
    mean_wait = probability * mean_dwell / (servers - load)

    shares, waits = [], []
    for seed in range(12):
        trace = demand(rate, mean_dwell, days=0.5, seed=seed)
        result = Engine(trace, pool(servers, 0, 0), ColdStartPolicy()).run()
        steady = trace.arrival_us > 1_000_000_000  # Skip the empty start.
        wait_s = (result.ready_us - trace.arrival_us)[steady] / 1e6
        shares.append(float(np.mean(wait_s > 0)))
        waits.append(float(wait_s.mean()))

    # Runs are independent, so their spread gives the error of the mean. Four standard
    # errors would be exceeded by chance about once in 500 runs (t, 11 degrees of freedom).
    for sample, theory in ((shares, probability), (waits, mean_wait)):
        error = np.std(sample, ddof=1) / np.sqrt(len(sample))
        assert abs(np.mean(sample) - theory) < 4 * error
        assert error < 0.05 * theory  # The check is precise enough to mean something.


def test_occupancy_obeys_littles_law() -> None:
    """Browser-seconds equal the summed lifetimes, computed from request data alone."""
    trace = demand(rate=0.3, mean_dwell_s=40, days=0.5, seed=9)
    result = Engine(trace, pool(10_000, 3, 1, hosts=400), ColdStartPolicy()).run()
    assert np.all(result.disposition == Disposition.READY)
    # Every request finds spare capacity, so a boot starts at once and takes 3 s.
    assert set((result.ready_us - trace.arrival_us).tolist()) == {3_000_000}
    provisioning, ready, busy, terminating = result.total.state_us[0]
    assert ready == 0
    assert provisioning == 3_000_000 * len(trace)
    assert busy == int(trace.dwell_us.sum())
    assert terminating == 1_000_000 * len(trace)
