"""T29-T37: hosts, launch limits and policy bounds."""

from typing import Any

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
from pydantic import ValidationError

from browserpool.config import HostFault, SimulatorConfig
from browserpool.controller.cold import ColdStartPolicy
from browserpool.schemas import Decision
from browserpool.simulator.engine import Engine, SimulationError


@pytest.mark.parametrize(
    "limit",
    [
        pytest.param({"hosts": 1, "host_cpu_millicores": 3999}, id="t29-cpu"),
        pytest.param({"hosts": 1, "host_memory_mb": 4095}, id="t30-memory"),
        pytest.param({"max_instances": 3}, id="t31-instances"),
        pytest.param({"launches_per_interval": 3}, id="t32-launch-rate"),
    ],
)
def test_t29_to_t32_each_limit_stops_the_fourth_browser(limit: dict[str, Any]) -> None:
    result = run(make_trace([Request(0, dwell_s=500)] * 4), make_config(**limit))
    assert ready_s(result)[:3] == [20, 20, 20]
    fourth = ready_s(result)[3]
    # The launch budget renews at 15 s. The other limits hold until the first cleanup at 530.
    assert fourth == (35 if "launches_per_interval" in limit else 550)


def test_t32_emergency_and_requested_launches_share_one_budget() -> None:
    config = make_config(launches_per_interval=5)
    policy = ScriptedPolicy({15: Decision(launch=10)})
    # Five requests at t = 0 use the first budget, so the pair from 14 s waits for the next.
    trace = make_trace([Request(0)] * 5 + [Request(14)] * 2)
    result = run(trace, config, policy)
    assert result.emergency_launches == 7
    assert result.controls[0].requested_launches == 10
    assert result.controls[0].admitted_launches == 3  # 5 renewed - 2 for the waiting pair


def test_t33_warm_bounds_override_the_policy() -> None:
    config = make_config(make_profile(min_warm=2, max_warm=4))
    policy = ScriptedPolicy({30: Decision(launch=50), 60: Decision(retire=50)})
    run(make_trace([], horizon_s=100), config, policy)
    ready = [o.profiles["standard"].ready for o in policy.seen]
    #                 t = 0, 15, 30, 45, 60, 75, 90
    assert ready == [0, 0, 2, 2, 4, 2, 2]


def test_t34_scaling_down_never_touches_busy_browsers() -> None:
    policy = ScriptedPolicy({0: Decision(launch=2), 45: Decision(retire=10)})
    result = run(make_trace([Request(30)]), policy=policy)
    assert outcomes(result) == ["COMPLETED"]
    assert result.controls[1].retired == 1


def test_t35_profiles_of_different_sizes_share_hosts() -> None:
    config = make_config(
        profiles={
            "standard": make_profile(),
            "heavy": make_profile(cpu_millicores=3000, memory_mb=3072),
        },
        hosts=2,
        host_cpu_millicores=4000,
    )
    names = ["heavy", "heavy", "heavy", "standard", "standard", "standard"]
    trace = make_trace(
        [Request(i, dwell_s=100, profile=n) for i, n in enumerate(names)],
        profiles=("standard", "heavy"),
    )
    # Two heavy and two standard fill both hosts. A blocked heavy must not block standard.
    assert ready_s(run(trace, config)) == [20, 21, 150, 23, 24, 151]


def test_t36_late_events_for_a_dead_browser_are_ignored() -> None:
    # Canceled at 30 s, but its completion was already scheduled for 80 s.
    result = run(make_trace([Request(0, cancel_s=30)]))
    assert outcomes(result) == ["CANCELED"]
    assert [t / 1e6 for t in result.total.state_us[0]] == [20, 0, 10, 10]


def test_t37_a_backlog_clears_after_an_outage() -> None:
    config = make_config(hosts=1, host_faults=(HostFault(at_s=1, host=0, down_s=99),))
    result = run(make_trace([Request(10), Request(11), Request(12, deadline_s=50)]), config)
    assert dispositions(result) == ["READY", "READY", "TIMEOUT"]
    assert ready_s(result)[:2] == [120, 120]


def test_bad_policies_and_configs_are_refused() -> None:
    trace = make_trace([])
    with pytest.raises(SimulationError, match="negative"):
        run(trace, policy=ScriptedPolicy({0: Decision(launch=-1)}))
    with pytest.raises(SimulationError, match="unknown"):
        run(trace, policy=ScriptedPolicy({0: Decision()}, profile="gpu"))
    with pytest.raises(ValueError, match="does not fit"):
        Engine(trace, make_config(host_cpu_millicores=1), ColdStartPolicy())
    with pytest.raises(ValidationError, match="host fault"):
        SimulatorConfig(hosts=1, host_faults=(HostFault(at_s=0, host=1, down_s=1),))
    engine = Engine(trace, make_config(), warm(0))
    engine.run()
    with pytest.raises(SimulationError, match="only once"):
        engine.run()


def test_policies_see_counts_but_no_hidden_facts() -> None:
    policy = ScriptedPolicy()
    run(make_trace([Request(1), Request(2)]), policy=policy)
    second = policy.seen[1].profiles["standard"]
    assert second.arrivals_since_last == 2
    assert second.queued == 2
    assert second.boot_ages_us == (14_000_000, 13_000_000)
    third = policy.seen[2].profiles["standard"]
    assert third.boots_completed_us == (20_000_000, 20_000_000)
    assert third.busy == 2
