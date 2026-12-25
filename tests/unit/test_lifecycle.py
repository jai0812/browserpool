"""T09-T18: one browser, one session, and every path to termination."""

import pytest
from builders import (
    Request,
    ScriptedPolicy,
    dispositions,
    make_config,
    make_profile,
    make_trace,
    outcomes,
    ready_s,
    run,
    warm,
)

from browserpool.config import HostFault
from browserpool.controller.cold import ColdStartPolicy
from browserpool.schemas import Decision, InstanceState
from browserpool.simulator.engine import Engine, SimulationError

P, R, B, T = range(4)


def launched_engine() -> Engine:
    engine = Engine(make_trace([Request(1), Request(2)]), make_config(), ColdStartPolicy())
    assert engine._launch(0, 0, emergency=False)
    return engine


def test_t09_a_cold_request_passes_through_every_state() -> None:
    result = run(make_trace([Request(5)]))
    assert dispositions(result) == ["READY"]
    assert outcomes(result) == ["COMPLETED"]
    assert ready_s(result) == [25]
    assert [t / 1e6 for t in result.total.state_us[0]] == [20, 0, 60, 10]


@pytest.mark.parametrize(
    ("before", "after"),
    [(P, B), (P, T), (R, P), (B, P), (T, R), (T, B), (R, InstanceState.TERMINATED)],
)
def test_t09_illegal_transitions_raise(before: int, after: int) -> None:
    engine = launched_engine()
    instance = next(iter(engine.hosts[0].instances.values()))
    instance.state = before
    with pytest.raises(SimulationError, match="illegal"):
        engine._move(instance, after, 0)


def test_t10_each_browser_serves_one_request() -> None:
    result = run(make_trace([Request(i * 100) for i in range(5)]))
    assert len(set(result.instance.tolist())) == 5


def test_t11_busy_never_returns_to_ready() -> None:
    engine = launched_engine()
    instance = next(iter(engine.hosts[0].instances.values()))
    engine._move(instance, R, 0)
    engine._assign(instance, 0, 0)
    with pytest.raises(SimulationError, match="illegal"):
        engine._move(instance, R, 0)


def test_t12_a_second_assignment_is_refused() -> None:
    engine = launched_engine()
    instance = next(iter(engine.hosts[0].instances.values()))
    engine._move(instance, R, 0)
    engine._assign(instance, 0, 0)
    with pytest.raises(SimulationError, match="twice"):
        engine._assign(instance, 1, 0)


def test_t13_even_back_to_back_requests_get_fresh_browsers() -> None:
    # The second request arrives as the first session ends, so reuse would look convenient.
    result = run(make_trace([Request(30, dwell_s=10), Request(40, dwell_s=10)]), policy=warm(1))
    assert result.instance.tolist() == [0, 1]
    assert ready_s(result) == [30, 60]


def test_t14_failed_boots_release_capacity_and_are_retried() -> None:
    config = make_config(make_profile(boot_failure_probability=1.0), max_instances=1)
    result = run(make_trace([Request(0, deadline_s=100)]), config)
    # Boots start at 0, 20 and 40; the third failure waits 1 s, the fourth 2 s.
    assert dispositions(result) == ["TIMEOUT"]
    assert result.boot_failures == 5
    assert result.instance.tolist() == [-1]


def test_t15_capacity_returns_only_after_teardown() -> None:
    config = make_config(max_instances=1)
    result = run(make_trace([Request(0), Request(1)]), config)
    # First: boot 0-20, busy 20-80, teardown 80-90. Only then can the second boot begin.
    assert ready_s(result) == [20, 110]


def test_t16_idle_browsers_expire() -> None:
    result = run(make_trace([Request(500)]), make_config(idle_ttl_s=100), warm(1))
    assert result.total.state_us[0][R] == 100_000_000
    assert result.instance.tolist() == [1]


@pytest.mark.parametrize(("timeout_s", "cap_s"), [(30, 10_000), (10_000, 30)])
def test_t17_sessions_stop_at_the_shorter_time_limit(timeout_s: float, cap_s: float) -> None:
    trace = make_trace([Request(0, dwell_s=60, timeout_s=timeout_s)])
    result = run(trace, make_config(max_session_s=cap_s))
    assert outcomes(result) == ["EXPIRED"]
    assert result.ended_us.tolist() == [50_000_000]


def test_t18_a_host_fault_ends_sessions_and_blocks_the_host() -> None:
    fault = HostFault(at_s=30, host=0, down_s=100)
    config = make_config(hosts=1, host_faults=(fault,))
    result = run(make_trace([Request(0), Request(35)]), config)
    assert outcomes(result) == ["FAILED", "COMPLETED"]
    assert ready_s(result) == [20, 150]  # The host returns at 130.


def test_t18_a_host_fault_covers_booting_idle_and_connecting_browsers() -> None:
    config = make_config(
        make_profile(boot_s=20),
        hosts=2,
        host_cpu_millicores=2000,
        host_faults=(HostFault(at_s=25, host=0, down_s=100),),
        dispatch={"kind": "constant", "value_s": 5},
    )
    policy = ScriptedPolicy({0: Decision(launch=2)})
    # At 25 s host 0 holds an idle browser and one connecting to the request from 22 s.
    result = run(make_trace([Request(22)]), config, policy)
    assert dispositions(result) == ["READY"]
    assert ready_s(result) == [50]  # A new boot on host 1 takes 25-45, then connection.
    assert result.warm_hit.tolist() == [0]

    booting = run(
        make_trace([Request(10)]),
        make_config(hosts=1, host_faults=(HostFault(at_s=25, host=0, down_s=10),)),
    )
    assert booting.boot_failures == 1
    assert ready_s(booting) == [55]


def test_t18_an_interrupted_request_takes_an_idle_browser_elsewhere() -> None:
    # One browser per host. The request is connecting on host 0 when that host stops, while an
    # idle browser waits on host 1. Found by the random search in tests/property.
    config = make_config(
        hosts=2,
        host_cpu_millicores=1000,
        host_faults=(HostFault(at_s=102, host=0, down_s=100),),
        dispatch={"kind": "constant", "value_s": 5},
    )
    result = run(make_trace([Request(100)]), config, warm(2))
    assert ready_s(result) == [107]
    assert result.instance.tolist() == [1]
    assert result.warm_hit.tolist() == [0]
