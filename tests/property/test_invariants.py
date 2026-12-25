"""Random workloads and platforms, with every rule checked after every event."""

import numpy as np
from builders import Request, ScriptedPolicy, make_trace
from hypothesis import given
from hypothesis import strategies as st

from browserpool.config import HostFault, Incident, Profile, SimulatorConfig, Uniform
from browserpool.evaluation.metrics import summarize
from browserpool.schemas import NEVER, Decision, Disposition
from browserpool.simulator.audit import Auditor
from browserpool.simulator.engine import Engine

# Whole seconds make simultaneous events common, which is where ordering bugs hide.
seconds = st.integers(0, 60)
requests = st.lists(
    st.builds(
        Request,
        at_s=seconds,
        dwell_s=seconds,
        deadline_s=st.integers(0, 30),
        cancel_s=st.none() | st.integers(1, 60),
        timeout_s=st.integers(1, 40),
        profile=st.sampled_from(["standard", "heavy"]),
    ),
    max_size=25,
).map(lambda rs: sorted(rs, key=lambda r: r.at_s))


def whole_seconds(high: int) -> st.SearchStrategy[dict[str, object]]:
    return st.integers(0, high).map(lambda s: {"kind": "constant", "value_s": s})


def profiles(cpu: int) -> st.SearchStrategy[Profile]:
    return st.builds(
        Profile,
        cpu_millicores=st.just(cpu),
        memory_mb=st.just(cpu),
        boot=whole_seconds(10) | st.just(Uniform(low_s=0, high_s=10)),
        teardown=whole_seconds(5),
        boot_failure_probability=st.sampled_from([0.0, 0.3, 1.0]),
        min_warm=st.integers(0, 2),
        max_warm=st.integers(2, 6),
    )


configs = st.builds(
    SimulatorConfig,
    profiles=st.fixed_dictionaries({"standard": profiles(1000), "heavy": profiles(3000)}),
    hosts=st.just(2),
    host_cpu_millicores=st.integers(3000, 8000),
    host_memory_mb=st.integers(3000, 8000),
    max_instances=st.integers(1, 8),
    max_queue=st.integers(0, 8),
    launches_per_interval=st.integers(0, 6),
    max_emergency_boots=st.integers(0, 4),
    idle_ttl_s=st.none() | st.integers(1, 30),
    max_session_s=st.integers(1, 60),
    dispatch=whole_seconds(4),
    drain_s=st.integers(0, 60),
    incidents=st.just(())
    | st.just((Incident(start_s=10, end_s=30, boot_time_factor=3, boot_failure_probability=0.5),)),
    host_faults=st.lists(
        st.builds(HostFault, at_s=seconds, host=st.integers(0, 1), down_s=st.integers(1, 30)),
        max_size=1,
    ).map(tuple),
)
scripts = st.dictionaries(
    st.sampled_from([0.0, 15.0, 30.0, 45.0]),
    st.builds(Decision, launch=st.integers(0, 8), retire=st.integers(0, 4)),
)


@given(requests, configs, scripts, st.integers(0, 5))
def test_no_workload_breaks_the_rules(
    items: list[Request], config: SimulatorConfig, script: dict[float, Decision], seed: int
) -> None:
    trace = make_trace(items, horizon_s=61, profiles=("standard", "heavy"))
    auditor = Auditor()
    result = Engine(trace, config, ScriptedPolicy(script), seed=seed, on_event=auditor).run()

    assert auditor.checks == result.events
    summary = summarize(trace, result, config)
    assert summary.dispositions["ready"] == sum(summary.outcomes.values())
    assert sum(summary.dispositions.values()) == len(items)
    assert min(min(row) for row in result.total.state_us) >= 0
    assert min(summary.cost_usd.values()) >= 0

    served = result.instance[result.instance != NEVER]
    assert len(np.unique(served)) == len(served)
    ready = result.disposition == Disposition.READY
    waits = result.ready_us - trace.arrival_us
    assert np.all((waits[ready] >= 0) & (waits[ready] < trace.deadline_us[ready]))
    ended = ready & (result.ended_us != NEVER)
    assert np.all((result.ended_us - result.ready_us)[ended] <= trace.timeout_us[ended])
