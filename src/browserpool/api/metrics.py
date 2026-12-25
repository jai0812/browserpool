"""Prometheus metrics for simulated runs.

Everything here describes the simulation, not this computer, and adds up over the runs since
the service started. Labels come from short fixed lists: never a run, request or error text.
"""

import threading
import time

import numpy as np
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

from browserpool.config import US
from browserpool.controller.forecast import ForecastTape
from browserpool.controller.predictive import PredictivePolicy
from browserpool.schemas import NEVER, Decision, Disposition, InstanceState, Observation, Policy
from browserpool.simulator.engine import Engine, RunResult

BUCKETS = (0.1, 0.25, 0.5, 1, 2, 5, 10, 30)
STATES = tuple(s for s in InstanceState if s != InstanceState.TERMINATED)
PENDING = int(Disposition.PENDING)
READY = int(Disposition.READY)


class RunCanceledError(RuntimeError):
    """The run was asked to stop."""


class Metrics:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()

        def counter(name: str, text: str, *labels: str) -> Counter:
            return Counter(
                f"browserpool_{name}", f"Simulated: {text}", labels, registry=self.registry
            )

        def gauge(name: str, text: str, *labels: str) -> Gauge:
            return Gauge(
                f"browserpool_{name}", f"Simulated: {text}", labels, registry=self.registry
            )

        def histogram(name: str, text: str) -> Histogram:
            return Histogram(
                f"browserpool_{name}",
                f"Simulated: {text}",
                ("profile",),
                registry=self.registry,
                buckets=BUCKETS,
            )

        self.requests = counter(
            "requests", "requests by how their wait ended", "outcome", "profile"
        )
        self.launches = counter("launches", "browsers started, by who asked", "reason")
        self.boot_failures = counter("boot_failures", "failed starts", "profile")
        self.cost = counter("cost_usd", "cost at assumed prices", "state")
        self.fallback = counter("controller_fallback", "decisions without a forecast", "reason")
        self.readiness = histogram("readiness_seconds", "wait of requests that became ready")
        self.queue_wait = histogram("queue_wait_seconds", "wait for a browser to be assigned")
        self.instances = gauge("resident_instances", "browsers by state", "state", "profile")
        self.queue = gauge("queue_depth", "requests waiting", "profile")
        self.arrivals = gauge("interval_arrivals", "arrivals in the last interval", "profile")
        self.forecast = gauge(
            "forecast_arrivals", "expected arrivals from now", "horizon", "profile"
        )
        self.clock = gauge("simulation_time_seconds", "time since the run began")
        self.active = gauge("run_active", "1 while a run is active", "scenario", "policy")


class RunWatcher:
    """Export what happens at every control decision, without changing any of them."""

    def __init__(
        self, metrics: Metrics, scenario: str, kind: str, pace: float | None, stop: threading.Event
    ) -> None:
        self._metrics = metrics
        self._active = metrics.active.labels(scenario, kind)
        self._pace = pace
        self._stop = stop
        self._policy: Policy | None = None
        self._predictive: PredictivePolicy | None = None
        self._tape: ForecastTape | None = None
        self._engine: Engine | None = None
        self._waiting: list[int] = []
        self._seen = 0
        self._sent: dict[tuple[str, str], float] = {}
        self._begin = 0.0
        self.progress_us = 0

    # --- what a replay calls ------------------------------------------------------------------

    def watch(
        self, policy: Policy, predictive: PredictivePolicy | None, tape: ForecastTape | None
    ) -> Policy:
        self._policy, self._predictive, self._tape = policy, predictive, tape
        return self

    def attach(self, engine: Engine) -> None:
        self._engine = engine
        self._begin = time.monotonic()
        self._active.set(1)

    def decide(self, observation: Observation) -> dict[str, Decision]:
        assert self._policy is not None  # noqa: S101 - `watch` ran first
        self._keep_pace(observation.now_us)
        decisions = dict(self._policy.decide(observation))
        self._export(observation)
        return decisions

    def finish(self, result: RunResult | None) -> None:
        """Add what happened after the last decision, and clear the gauges."""
        if self._engine is not None and result is not None:
            for name, count in zip(self._engine.names, self._engine._seen_failures, strict=True):
                self._metrics.boot_failures.labels(name).inc(count)
            self._totals(self._engine._horizon_us + round(self._engine.config.drain_s * US))
        for name in self._engine.names if self._engine else ():
            for state in STATES:
                self._metrics.instances.labels(state.name.lower(), name).set(0)
            self._metrics.queue.labels(name).set(0)
            self._metrics.arrivals.labels(name).set(0)
        self._metrics.forecast.clear()
        self._active.set(0)

    # --- details ------------------------------------------------------------------------------

    def _keep_pace(self, now_us: int) -> None:
        delay = 0.0
        if self._pace is not None:
            delay = self._begin + now_us / US / self._pace - time.monotonic()
        if self._stop.wait(delay) if delay > 0 else self._stop.is_set():
            raise RunCanceledError("the run was canceled")

    def _export(self, observation: Observation) -> None:
        metrics, now = self._metrics, observation.now_us
        self.progress_us = now
        metrics.clock.set(now / US)
        for name, seen in observation.profiles.items():
            counts = (len(seen.boot_ages_us), seen.ready, seen.busy, seen.terminating)
            for state, count in zip(STATES, counts, strict=True):
                metrics.instances.labels(state.name.lower(), name).set(count)
            metrics.queue.labels(name).set(seen.queued)
            metrics.arrivals.labels(name).set(seen.arrivals_since_last or 0)
            metrics.boot_failures.labels(name).inc(seen.boot_failures_since_last)
        self._export_forecast(now)
        self._totals(now)

    def _export_forecast(self, now_us: int) -> None:
        if self._tape is None:
            return
        tick = now_us // self._tape.interval_us
        for name, forecast in self._tape.profiles.items():
            if tick >= len(forecast.mean):
                continue
            for horizon, value in zip(self._tape.horizons_us, forecast.mean[tick], strict=True):
                if np.isfinite(value):
                    label = f"{horizon // US}s"
                    self._metrics.forecast.labels(label, name).set(float(value))

    def _totals(self, now_us: int) -> None:
        engine, metrics = self._engine, self._metrics
        assert engine is not None  # noqa: S101 - a decision needs an engine
        cost = engine.ledger.usage(now_us).cost_usd(engine.config.costs, engine.profiles)
        for state, usd in cost.items():
            self._raise_to(metrics.cost.labels(state), ("cost", state), usd)
        emergency = engine._emergency_launches
        launches = {"emergency": emergency, "policy": sum(engine.ledger.launches) - emergency}
        for reason, count in launches.items():
            self._raise_to(metrics.launches.labels(reason), ("launch", reason), count)
        if self._predictive is not None:
            for reason, count in self._predictive.reasons.items():
                if reason.startswith("fallback-"):
                    child = metrics.fallback.labels(reason.removeprefix("fallback-"))
                    self._raise_to(child, ("fallback", reason), count)
        self._resolve(engine)

    def _raise_to(self, counter: Counter, key: tuple[str, str], total: float) -> None:
        change = total - self._sent.get(key, 0.0)
        if change > 0:
            counter.inc(change)
            self._sent[key] = total

    def _resolve(self, engine: Engine) -> None:
        """Count each request once, when its wait has ended."""
        self._waiting.extend(range(self._seen, engine.arrived))
        self._seen = engine.arrived
        still = []
        for request in self._waiting:
            disposition = int(engine.disposition[request])
            if disposition == PENDING:
                still.append(request)
                continue
            name = engine.names[engine._profile_of[request]]
            self._metrics.requests.labels(Disposition(disposition).name.lower(), name).inc()
            arrival = engine._arrival[request]
            if engine.assigned[request] != NEVER:
                self._metrics.queue_wait.labels(name).observe(
                    (engine.assigned[request] - arrival) / US
                )
            if disposition == READY:
                self._metrics.readiness.labels(name).observe(
                    (engine.ready_at[request] - arrival) / US
                )
        self._waiting = still
