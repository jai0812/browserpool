"""Break the engine on purpose. Each fault must be caught, or the checks prove little."""

import pytest
from builders import Request, dispositions, make_config, make_trace, run, warm

from browserpool.schemas import NEVER
from browserpool.simulator import engine as module
from browserpool.simulator.audit import InvariantError
from browserpool.simulator.engine import Engine, Instance, SimulationError
from browserpool.simulator.ledger import Ledger

TRACE = make_trace([Request(30, dwell_s=10), Request(41, dwell_s=10), Request(41)])


def test_the_unbroken_engine_passes() -> None:
    assert dispositions(run(TRACE, policy=warm(1))) == ["READY"] * 3


def test_reusing_a_browser_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    def reuse(self: Engine, instance: Instance, outcome: int, now: int) -> None:
        del self._serving[instance.request]
        self._move(instance, module.READY, now)

    monkeypatch.setattr(Engine, "_end_session", reuse)
    with pytest.raises(SimulationError, match="illegal"):
        run(TRACE, policy=warm(1))

    # Even with the transition check removed, the independent auditor notices.
    monkeypatch.setattr(module, "ALLOWED", module.ALLOWED | {(module.BUSY, module.READY)})
    with pytest.raises(InvariantError, match="used instance"):
        run(TRACE, policy=warm(1))


def test_assigning_one_browser_twice_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    idle: list[Instance] = []
    original = Engine._oldest_idle

    def sticky(self: Engine, profile: int) -> Instance | None:
        found = original(self, profile)
        if found is not None:
            idle.append(found)
        return found or (idle[-1] if idle else None)

    monkeypatch.setattr(Engine, "_oldest_idle", sticky)
    with pytest.raises(SimulationError, match="twice"):
        run(make_trace([Request(100), Request(100)]), policy=warm(1))


def test_releasing_capacity_before_cleanup_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    original = Engine._terminate

    def early(self: Engine, instance: Instance, now: int) -> None:
        original(self, instance, now)
        instance.host.cpu_free += self.profiles[instance.profile].cpu_millicores

    monkeypatch.setattr(Engine, "_terminate", early)
    with pytest.raises(InvariantError, match="CPU"):
        run(TRACE)


def test_losing_queue_order_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    original = Engine._arrive

    def push_in(self: Engine, request: int, now: int) -> None:
        original(self, request, now)
        self.queues[0].rotate(1)

    monkeypatch.setattr(Engine, "_arrive", push_in)
    with pytest.raises(InvariantError, match="order"):
        run(TRACE)


def test_treating_the_deadline_as_on_time_changes_a_known_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    trace = make_trace([Request(0, deadline_s=20)])
    assert dispositions(run(trace)) == ["TIMEOUT"]
    monkeypatch.setattr(module, "P_LIMIT", module.P_ARRIVAL)
    assert dispositions(run(trace)) == ["READY"]


def test_skipping_a_state_charge_changes_a_known_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    trace = make_trace([Request(50)])
    monkeypatch.setattr(Ledger, "leave", lambda self, p, s, now: None)
    with pytest.raises(InvariantError, match="count"):
        run(trace, make_config(), warm(1))


def test_instances_start_unassigned() -> None:
    engine = Engine(TRACE, make_config(), warm(0))
    assert engine._launch(0, 0, emergency=False)
    assert next(iter(engine.hosts[0].instances.values())).request == NEVER
