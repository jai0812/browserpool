"""Recompute the engine's state from scratch after each event and compare.

This is slow and meant for tests. It deliberately does not trust the engine's running totals.
"""

from collections import Counter

from browserpool.schemas import NEVER, Disposition, InstanceState
from browserpool.simulator.engine import Engine


class InvariantError(AssertionError):
    """The engine broke a rule that must always hold."""


class Auditor:
    def __init__(self) -> None:
        self.checks = 0
        self._now = 0
        self._served: dict[int, int] = {}

    def __call__(self, engine: Engine, now: int) -> None:
        self.checks += 1
        self._require(now >= self._now, "time moved backwards")
        self._now = now
        self._check_resources(engine)
        self._check_requests(engine)

    def _check_resources(self, engine: Engine) -> None:
        config = engine.config
        states: Counter[tuple[int, int]] = Counter()
        busy: list[int] = []
        for host in engine.hosts:
            cpu = memory = 0
            for instance in host.instances.values():
                need = engine.profiles[instance.profile]
                cpu += need.cpu_millicores
                memory += need.memory_mb
                states[instance.profile, instance.state] += 1
                self._require(instance.state != InstanceState.TERMINATED, "dead but resident")
                if instance.request != NEVER:
                    first = self._served.setdefault(instance.instance_id, instance.request)
                    self._require(first == instance.request, "an instance was reused")
                if instance.state == InstanceState.BUSY:
                    busy.append(instance.request)
                elif instance.state == InstanceState.READY:
                    self._require(instance.request == NEVER, "a used instance became ready")
            self._require(cpu <= config.host_cpu_millicores, "host CPU exceeded")
            self._require(memory <= config.host_memory_mb, "host memory exceeded")
            self._require(host.cpu_free == config.host_cpu_millicores - cpu, "CPU count drifted")
            self._require(host.memory_free == config.host_memory_mb - memory, "memory drifted")
        self._require(sum(states.values()) == engine.ledger.resident, "resident count drifted")
        self._require(engine.ledger.resident <= config.max_instances, "instance cap exceeded")
        self._require(len(set(busy)) == len(busy), "a request holds two instances")
        for profile, counts in enumerate(engine.ledger.counts):
            for state, count in enumerate(counts):
                self._require(count == states[profile, state], "state count drifted")

    def _check_requests(self, engine: Engine) -> None:
        for profile, queue in enumerate(engine.queues):
            waiting = [r for r in queue if engine.disposition[r] == Disposition.PENDING]
            self._require(len(waiting) == engine.queued[profile], "queue count drifted")
            self._require(waiting == sorted(set(waiting)), "queue is out of order")
            ready = engine.ledger.counts[profile][InstanceState.READY]
            self._require(not (waiting and ready), "a request waits beside a ready browser")

    @staticmethod
    def _require(condition: bool, message: str) -> None:
        if not condition:
            raise InvariantError(message)
