"""The event engine: it owns all resource state and applies every policy's decisions.

Events are ordered by (time, priority, sequence). At one instant the order is: cleanup and
session ends, cancellations and deadlines, boots and connections, arrivals, idle expiry and
retries, control decisions, then the end of the horizon. A connection that completes exactly
at its deadline is therefore late.

An event may cause another at the same instant, for example with a zero-length boot. The new
event runs next according to the same ordering.
"""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from heapq import heappop, heappush

import numpy as np

from browserpool.config import SimulatorConfig, to_us
from browserpool.randomness import LaunchDraws, stream
from browserpool.schemas import (
    NEVER,
    Decision,
    Disposition,
    InstanceState,
    Int8Array,
    Int64Array,
    Observation,
    Policy,
    ProfileObservation,
    SessionOutcome,
    Trace,
)
from browserpool.simulator.ledger import Ledger, Usage

# Plain integers: enum attribute lookups are measurably slow in the event loop.
PROVISIONING, READY, BUSY, TERMINATING, TERMINATED = (int(s) for s in InstanceState)
PENDING = int(Disposition.PENDING)

P_CLEANUP, P_LIMIT, P_BOOT, P_ARRIVAL, P_IDLE, P_CONTROL, P_HORIZON, P_STOP = range(8)

ALLOWED = frozenset(
    {
        (PROVISIONING, READY),
        (PROVISIONING, TERMINATED),
        (READY, BUSY),
        (READY, TERMINATING),
        (BUSY, TERMINATING),
        (TERMINATING, TERMINATED),
    }
)


class SimulationError(RuntimeError):
    """The engine reached a state that its rules forbid."""


class Instance:
    """One browser process. It serves at most one request and is never reused."""

    __slots__ = (
        "emergency",
        "host",
        "instance_id",
        "launched_us",
        "ordinal",
        "profile",
        "request",
        "state",
        "teardown_us",
    )

    def __init__(
        self,
        instance_id: int,
        profile: int,
        ordinal: int,
        host: "Host",
        launched_us: int,
        teardown_us: int,
        emergency: bool,
    ) -> None:
        self.instance_id = instance_id
        self.profile = profile
        self.ordinal = ordinal
        self.host = host
        self.launched_us = launched_us
        self.teardown_us = teardown_us
        self.emergency = emergency
        self.state = PROVISIONING
        self.request = NEVER


class Host:
    __slots__ = ("cpu_free", "instances", "memory_free", "up")

    def __init__(self, cpu: int, memory: int) -> None:
        self.cpu_free = cpu
        self.memory_free = memory
        self.up = True
        self.instances: dict[int, Instance] = {}


@dataclass(frozen=True, slots=True)
class ControlRecord:
    """What a policy asked for and what the limits allowed."""

    now_us: int
    profile: str
    requested_launches: int
    admitted_launches: int
    retired: int
    reason: str


@dataclass(frozen=True, slots=True)
class RunResult:
    """Outcome per request (in trace order) and totals for the run."""

    disposition: Int8Array
    outcome: Int8Array
    assigned_us: Int64Array
    ready_us: Int64Array
    ended_us: Int64Array
    instance: Int64Array
    warm_hit: Int8Array
    before_horizon: Usage
    total: Usage
    boot_failures: int
    emergency_launches: int
    peak_resident: int
    peak_queued: int
    events: int
    controls: tuple[ControlRecord, ...]


class Engine:
    """Replays one trace against one policy. Use an instance once."""

    def __init__(
        self,
        trace: Trace,
        config: SimulatorConfig,
        policy: Policy,
        *,
        seed: int | None = None,
        on_event: Callable[["Engine", int], None] | None = None,
    ) -> None:
        missing = set(trace.profiles) - set(config.profiles)
        if missing:
            raise ValueError(f"trace uses profiles the simulator lacks: {sorted(missing)}")
        seed = trace.seed if seed is None else seed
        self.config = config
        self.policy = policy
        self._on_event = on_event
        self._horizon_us = trace.horizon_us

        self.names = tuple(config.profiles)
        self.profiles = [config.profiles[name] for name in self.names]
        count = len(self.names)
        self._draws = [
            LaunchDraws(seed, name, p.boot, p.teardown)
            for name, p in zip(self.names, self.profiles, strict=True)
        ]
        for p in self.profiles:
            if p.cpu_millicores > config.host_cpu_millicores or p.memory_mb > config.host_memory_mb:
                raise ValueError("a profile does not fit on an empty host")

        # Requests, as plain lists because element access is much faster than NumPy's.
        size = len(trace)
        codes = np.array([self.names.index(name) for name in trace.profiles], dtype=np.int64)
        session_cap = to_us(config.max_session_s)
        self._arrival: list[int] = trace.arrival_us.tolist()
        self._dwell: list[int] = trace.dwell_us.tolist()
        self._deadline: list[int] = trace.deadline_us.tolist()
        self._cancel: list[int] = trace.cancel_us.tolist()
        self._ttl: list[int] = np.minimum(trace.timeout_us, session_cap).tolist()
        self._profile_of: list[int] = codes[trace.profile].tolist()
        self._dispatch: list[int] = config.dispatch.sample_us(
            stream(seed, "dispatch"), size
        ).tolist()
        self.disposition = [PENDING] * size
        self.outcome = [int(SessionOutcome.NONE)] * size
        self.assigned = [NEVER] * size
        self.ready_at = [NEVER] * size
        self.ended = [NEVER] * size
        self.served_by = [NEVER] * size
        self.warm = [0] * size
        self._serving: dict[int, Instance] = {}

        # Pool.
        self.hosts = [
            Host(config.host_cpu_millicores, config.host_memory_mb) for _ in range(config.hosts)
        ]
        self.ledger = Ledger(count)
        self.queued = [0] * count
        self.total_queued = 0
        self.arrived = 0
        # Entries are removed lazily, so these can hold items that are no longer waiting.
        self.queues: list[deque[int]] = [deque() for _ in range(count)]
        self._idle: list[deque[Instance]] = [deque() for _ in range(count)]
        self._booting: list[dict[int, Instance]] = [{} for _ in range(count)]
        self._next_id = 0
        self._emergency_booting = 0
        self._budget = config.launches_per_interval
        self._failure_run = [0] * count
        self._blocked_until = [0] * count
        self._draining = False

        # Since the last observation.
        self._seen_arrivals = [0] * count
        self._seen_boots: list[list[int]] = [[] for _ in range(count)]
        self._seen_failures = [0] * count

        self._incidents = [
            (to_us(i.start_s), to_us(i.end_s), i.boot_time_factor, i.boot_failure_probability)
            for i in config.incidents
        ]
        self._interval_us = to_us(config.decision_interval_s)
        self._idle_ttl_us = None if config.idle_ttl_s is None else to_us(config.idle_ttl_s)
        self._boot_failures = 0
        self._emergency_launches = 0
        self._peak_queued = 0
        self._controls: list[ControlRecord] = []
        self._at_horizon: Usage | None = None
        self._heap: list[tuple[int, int, int, Callable[..., None], object]] = []
        self._sequence = 0
        self._started = False

    # --- running ------------------------------------------------------------------------------

    def run(self) -> RunResult:
        if self._started:
            raise SimulationError("an engine can run only once")
        self._started = True
        stop_us = self._horizon_us + to_us(self.config.drain_s)
        self._push(0, P_CONTROL, self._control, None)
        self._push(self._horizon_us, P_HORIZON, self._end_horizon, None)
        self._push(stop_us, P_STOP, self._stop, None)
        for fault in self.config.host_faults:
            down, up = to_us(fault.at_s), to_us(fault.at_s + fault.down_s)
            self._push(down, P_CLEANUP, self._host_down, self.hosts[fault.host])
            self._push(up, P_CLEANUP, self._host_up, self.hosts[fault.host])

        heap, arrival, on_event = self._heap, self._arrival, self._on_event
        size = len(arrival)
        events = 0
        # Arrivals are already sorted, so they are merged in and never enter the heap.
        while heap:
            time, priority = heap[0][0], heap[0][1]
            if self.arrived < size and (arrival[self.arrived], P_ARRIVAL) < (time, priority):
                now = arrival[self.arrived]
                self.arrived += 1
                self._arrive(self.arrived - 1, now)
            else:
                now, _, _, handler, subject = heappop(heap)
                handler(subject, now)
            events += 1
            if on_event is not None:
                on_event(self, now)
        return self._result(events, stop_us)

    def _push(
        self, time: int, priority: int, handler: Callable[..., None], subject: object
    ) -> None:
        self._sequence += 1
        heappush(self._heap, (time, priority, self._sequence, handler, subject))

    # --- requests -----------------------------------------------------------------------------

    def _arrive(self, request: int, now: int) -> None:
        profile = self._profile_of[request]
        self._seen_arrivals[profile] += 1
        if self._deadline[request] <= 0:
            self.disposition[request] = Disposition.REJECTED
            return
        instance = self._oldest_idle(profile)
        if instance is None and self.queued[profile] >= self.config.max_queue:
            self.disposition[request] = Disposition.REJECTED
            return
        if self._cancel[request] != NEVER:
            self._push(now + self._cancel[request], P_LIMIT, self._cancel_request, request)
        if instance is not None:
            self.warm[request] = 1
            self._assign(instance, request, now)
            if self._dispatch[request] >= self._deadline[request]:
                self._push(now + self._deadline[request], P_LIMIT, self._expire_request, request)
            return
        self._push(now + self._deadline[request], P_LIMIT, self._expire_request, request)
        self.queues[profile].append(request)
        self._add_queued(profile, 1)
        self._launch_for_queue(now)

    def _add_queued(self, profile: int, change: int) -> None:
        self.queued[profile] += change
        self.total_queued += change
        self._peak_queued = max(self._peak_queued, self.total_queued)

    def _oldest_queued(self, profile: int) -> int | None:
        queue = self.queues[profile]
        while queue and self.disposition[queue[0]] != PENDING:
            queue.popleft()
        return queue[0] if queue else None

    def _assign(self, instance: Instance, request: int, now: int) -> None:
        if instance.request != NEVER or self.disposition[request] != PENDING:
            raise SimulationError("an instance or request was assigned twice")
        if request in self._serving:
            raise SimulationError("a request was given two instances")
        self._move(instance, BUSY, now)
        instance.request = request
        self._serving[request] = instance
        self.assigned[request] = now
        self.served_by[request] = instance.instance_id
        self._push(now + self._dispatch[request], P_BOOT, self._connected, instance)

    def _connected(self, instance: Instance, now: int) -> None:
        if instance.state != BUSY:
            return  # The request expired, was canceled or lost its host while connecting.
        request = instance.request
        self.disposition[request] = Disposition.READY
        self.ready_at[request] = now
        length = min(self._dwell[request], self._ttl[request])
        self._push(now + length, P_CLEANUP, self._finish_session, instance)

    def _finish_session(self, instance: Instance, now: int) -> None:
        if instance.state != BUSY:
            return
        request = instance.request
        expired = self._dwell[request] > self._ttl[request]
        self._end_session(
            instance, SessionOutcome.EXPIRED if expired else SessionOutcome.COMPLETED, now
        )

    def _end_session(self, instance: Instance, outcome: SessionOutcome, now: int) -> None:
        self.outcome[instance.request] = outcome
        self.ended[instance.request] = now
        self._terminate(instance, now)

    def _cancel_request(self, request: int, now: int) -> None:
        if self.disposition[request] == PENDING:
            self._give_up(request, Disposition.CANCELED, now)
        elif request in self._serving:
            self._end_session(self._serving[request], SessionOutcome.CANCELED, now)

    def _expire_request(self, request: int, now: int) -> None:
        if self.disposition[request] == PENDING:
            self._give_up(request, Disposition.TIMEOUT, now)

    def _give_up(self, request: int, disposition: Disposition, now: int) -> None:
        self.disposition[request] = disposition
        instance = self._serving.get(request)
        if instance is None:
            self._add_queued(self._profile_of[request], -1)
        else:
            self._terminate(instance, now)

    # --- instances ----------------------------------------------------------------------------

    def _move(self, instance: Instance, state: int, now: int) -> None:
        """Make the only kind of state change there is, and account for it."""
        if (instance.state, state) not in ALLOWED:
            raise SimulationError(f"illegal transition {instance.state} -> {state}")
        ledger = self.ledger
        ledger.leave(instance.profile, instance.state, now)
        instance.state = state
        if state != TERMINATED:
            ledger.enter(instance.profile, state, now)
            return
        ledger.resident -= 1
        host, profile = instance.host, self.profiles[instance.profile]
        host.cpu_free += profile.cpu_millicores
        host.memory_free += profile.memory_mb
        del host.instances[instance.instance_id]

    def _oldest_idle(self, profile: int) -> Instance | None:
        idle = self._idle[profile]
        while idle:
            instance = idle.popleft()
            if instance.state == READY:
                return instance
        return None

    def _find_host(self, profile: int) -> Host | None:
        need = self.profiles[profile]
        for host in self.hosts:
            if (
                host.up
                and host.cpu_free >= need.cpu_millicores
                and host.memory_free >= need.memory_mb
            ):
                return host
        return None

    def _launch(self, profile: int, now: int, *, emergency: bool) -> bool:
        """Start one browser if every shared limit allows it."""
        if (
            self._budget <= 0
            or self.ledger.resident >= self.config.max_instances
            or now < self._blocked_until[profile]
        ):
            return False
        host = self._find_host(profile)
        if host is None:
            return False
        need = self.profiles[profile]
        ordinal = self.ledger.launches[profile]
        boot_us, failure_draw, teardown_us = self._draws[profile].get(ordinal)
        failure_probability = need.boot_failure_probability
        for start, end, factor, probability in self._incidents:
            if start <= now < end:
                boot_us = round(boot_us * factor)
                if probability is not None:
                    failure_probability = probability

        instance = Instance(self._next_id, profile, ordinal, host, now, teardown_us, emergency)
        self._next_id += 1
        self._budget -= 1
        host.cpu_free -= need.cpu_millicores
        host.memory_free -= need.memory_mb
        host.instances[instance.instance_id] = instance
        self._booting[profile][instance.instance_id] = instance
        ledger = self.ledger
        ledger.launches[profile] += 1
        ledger.enter(profile, PROVISIONING, now)
        ledger.resident += 1
        ledger.peak_resident = max(ledger.peak_resident, ledger.resident)
        if emergency:
            self._emergency_booting += 1
            self._emergency_launches += 1
        handler = self._boot_failed if failure_draw < failure_probability else self._booted
        self._push(now + boot_us, P_BOOT, handler, instance)
        return True

    def _launch_for_queue(self, now: int) -> None:
        """Start boots for waiting requests: the same emergency rule for every policy.

        Boots already under way count towards the queue, whoever asked for them. When
        profiles compete for capacity, the one with the longest-waiting request goes first.
        """
        if self.total_queued == 0:
            return
        waiting = [
            (head, profile)
            for profile in range(len(self.names))
            if self.queued[profile] > len(self._booting[profile])
            and (head := self._oldest_queued(profile)) is not None
        ]
        for _, profile in sorted(waiting):
            while (
                self.queued[profile] > len(self._booting[profile])
                and self._emergency_booting < self.config.max_emergency_boots
                and self._launch(profile, now, emergency=True)
            ):
                pass

    def _stop_booting(self, instance: Instance) -> None:
        del self._booting[instance.profile][instance.instance_id]
        if instance.emergency:
            self._emergency_booting -= 1

    def _booted(self, instance: Instance, now: int) -> None:
        if instance.state != PROVISIONING:
            return
        profile = instance.profile
        self._stop_booting(instance)
        self._failure_run[profile] = 0
        self._seen_boots[profile].append(now - instance.launched_us)
        self._move(instance, READY, now)
        request = self._oldest_queued(profile)
        if request is not None:
            self.queues[profile].popleft()
            self._add_queued(profile, -1)
            self._assign(instance, request, now)
        elif self._draining:
            self._terminate(instance, now)
        else:
            self._idle[profile].append(instance)
            if self._idle_ttl_us is not None:
                self._push(now + self._idle_ttl_us, P_IDLE, self._idle_expired, instance)
        if instance.emergency:
            self._launch_for_queue(now)  # An emergency slot is free again.

    def _boot_failed(self, instance: Instance, now: int) -> None:
        if instance.state != PROVISIONING:
            return
        profile = instance.profile
        self._stop_booting(instance)
        self._boot_failures += 1
        self._seen_failures[profile] += 1
        self._move(instance, TERMINATED, now)
        self._failure_run[profile] += 1
        excess = self._failure_run[profile] - self.config.failures_before_backoff
        if excess >= 0:
            wait_s = min(
                self.config.backoff_base_s * 2.0 ** min(excess, 30), self.config.backoff_max_s
            )
            self._blocked_until[profile] = now + to_us(wait_s)
            self._push(self._blocked_until[profile], P_IDLE, self._retry, None)
        self._launch_for_queue(now)

    def _retry(self, _: None, now: int) -> None:
        self._launch_for_queue(now)

    def _idle_expired(self, instance: Instance, now: int) -> None:
        if instance.state == READY:
            self._terminate(instance, now)

    def _terminate(self, instance: Instance, now: int) -> None:
        if instance.request != NEVER:
            del self._serving[instance.request]
        self._move(instance, TERMINATING, now)
        self._push(now + instance.teardown_us, P_CLEANUP, self._cleaned, instance)

    def _cleaned(self, instance: Instance, now: int) -> None:
        self._move(instance, TERMINATED, now)
        self._launch_for_queue(now)

    # --- hosts --------------------------------------------------------------------------------

    def _host_down(self, host: Host, now: int) -> None:
        host.up = False
        interrupted = []
        for instance in list(host.instances.values()):
            if instance.state == PROVISIONING:
                self._stop_booting(instance)
                self._boot_failures += 1
                self._seen_failures[instance.profile] += 1
                self._move(instance, TERMINATED, now)
            elif instance.state == READY:
                self._terminate(instance, now)
            elif instance.state == BUSY:
                if self.disposition[instance.request] == PENDING:
                    interrupted.append(instance.request)
                    self._terminate(instance, now)
                else:
                    self._end_session(instance, SessionOutcome.FAILED, now)
        # A request that was still connecting returns to the front of its queue.
        for request in sorted(interrupted, reverse=True):
            profile = self._profile_of[request]
            self.assigned[request] = self.served_by[request] = NEVER
            if self.warm[request]:
                self.warm[request] = 0
                deadline = self._arrival[request] + self._deadline[request]
                self._push(deadline, P_LIMIT, self._expire_request, request)
            self.queues[profile].appendleft(request)
            self._add_queued(profile, 1)
        # Browsers may be idle on other hosts, because the queue was empty until now.
        for profile in range(len(self.names)):
            while self.queued[profile] and (idle := self._oldest_idle(profile)) is not None:
                waiting = self._oldest_queued(profile)
                assert waiting is not None  # noqa: S101 - the count says one is waiting
                self.queues[profile].popleft()
                self._add_queued(profile, -1)
                self._assign(idle, waiting, now)
        self._launch_for_queue(now)

    def _host_up(self, host: Host, now: int) -> None:
        host.up = True
        self._launch_for_queue(now)

    # --- control ------------------------------------------------------------------------------

    def _control(self, _: None, now: int) -> None:
        if now > 0:  # The first interval's budget is set at the start of the run.
            self._budget = self.config.launches_per_interval
        self._launch_for_queue(now)
        if not self._draining:
            decisions = self.policy.decide(self._observe(now))
            unknown = set(decisions) - set(self.names)
            if unknown:
                raise SimulationError(f"policy returned unknown profiles: {sorted(unknown)}")
            for profile, name in enumerate(self.names):
                self._apply(profile, decisions.get(name, Decision()), now)
        if not self._draining or self.ledger.resident or self.total_queued:
            self._push(now + self._interval_us, P_CONTROL, self._control, None)

    def free_slots(self, profile: int) -> int:
        """Return how many more browsers of this profile could start now."""
        need = self.profiles[profile]
        fit = sum(
            min(h.cpu_free // need.cpu_millicores, h.memory_free // need.memory_mb)
            for h in self.hosts
            if h.up
        )
        return min(fit, self.config.max_instances - self.ledger.resident)

    def _observe(self, now: int) -> Observation:
        profiles = {}
        for i, name in enumerate(self.names):
            counts = self.ledger.counts[i]
            profiles[name] = ProfileObservation(
                ready=counts[READY],
                busy=counts[BUSY],
                terminating=counts[TERMINATING],
                queued=self.queued[i],
                boot_ages_us=tuple(now - b.launched_us for b in self._booting[i].values()),
                arrivals_since_last=self._seen_arrivals[i],
                boots_completed_us=tuple(self._seen_boots[i]),
                boot_failures_since_last=self._seen_failures[i],
                free_slots=self.free_slots(i),
            )
            self._seen_arrivals[i] = self._seen_failures[i] = 0
            self._seen_boots[i] = []
        return Observation(now, self._budget, profiles)

    def _apply(self, profile: int, decision: Decision, now: int) -> None:
        if decision.launch < 0 or decision.retire < 0:
            raise SimulationError("a policy asked for a negative change")
        limits, counts = self.profiles[profile], self.ledger.counts[profile]
        retired = 0
        while retired < decision.retire and counts[READY] > limits.min_warm:
            instance = self._oldest_idle(profile)
            if instance is None:
                break
            self._terminate(instance, now)
            retired += 1
        supply = counts[READY] + counts[PROVISIONING]
        wanted = max(decision.launch, limits.min_warm - supply)
        wanted = min(wanted, limits.max_warm - supply)
        launched = 0
        while launched < wanted and self._launch(profile, now, emergency=False):
            launched += 1
        if decision.launch or launched or decision.retire:
            self._controls.append(
                ControlRecord(
                    now,
                    self.names[profile],
                    decision.launch,
                    launched,
                    retired,
                    decision.reason,
                )
            )

    # --- ending -------------------------------------------------------------------------------

    def _end_horizon(self, _: None, now: int) -> None:
        """Stop speculative capacity, and let queued and active work finish."""
        self._at_horizon = self.ledger.usage(now)
        self._draining = True
        for profile in range(len(self.names)):
            while (instance := self._oldest_idle(profile)) is not None:
                self._terminate(instance, now)

    def _stop(self, _: None, now: int) -> None:
        """Cut off whatever is unfinished when the drain period ends."""
        for request in range(len(self.disposition)):
            if self.disposition[request] == PENDING:
                self.disposition[request] = Disposition.CENSORED
                if request not in self._serving:
                    self._add_queued(self._profile_of[request], -1)
        for request in self._serving:
            if self.disposition[request] == Disposition.READY:
                self.outcome[request] = SessionOutcome.CENSORED
        self._heap.clear()

    def _result(self, events: int, stop_us: int) -> RunResult:
        if self._at_horizon is None:
            raise SimulationError("the run ended before its horizon")
        return RunResult(
            disposition=np.array(self.disposition, dtype=np.int8),
            outcome=np.array(self.outcome, dtype=np.int8),
            assigned_us=np.array(self.assigned, dtype=np.int64),
            ready_us=np.array(self.ready_at, dtype=np.int64),
            ended_us=np.array(self.ended, dtype=np.int64),
            instance=np.array(self.served_by, dtype=np.int64),
            warm_hit=np.array(self.warm, dtype=np.int8),
            before_horizon=self._at_horizon,
            total=self.ledger.usage(stop_us),
            boot_failures=self._boot_failures,
            emergency_launches=self._emergency_launches,
            peak_resident=self.ledger.peak_resident,
            peak_queued=self._peak_queued,
            events=events,
            controls=tuple(self._controls),
        )
