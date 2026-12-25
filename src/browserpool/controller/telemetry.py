"""Shows a policy the demand counts that a flawed metrics pipeline would deliver.

Only demand counts pass through that pipeline. Pool state comes from the scheduler itself,
which always knows its own browsers.
"""

from collections import deque
from collections.abc import Mapping
from dataclasses import replace
from math import ceil

from browserpool.config import Telemetry, to_us
from browserpool.schemas import Decision, Observation, Policy


class DelayedTelemetry:
    def __init__(self, policy: Policy, telemetry: Telemetry, interval_us: int) -> None:
        self._policy = policy
        self._interval_us = interval_us
        self._gaps = [(to_us(g.start_s), to_us(g.end_s)) for g in telemetry.gaps]
        lag = ceil(to_us(telemetry.delay_s) / interval_us)
        self._pending: deque[dict[str, int | None]] = deque([{}] * lag)

    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        end, start = observation.now_us, observation.now_us - self._interval_us
        lost = any(start < gap_end and end > gap_start for gap_start, gap_end in self._gaps)
        self._pending.append(
            {n: None if lost else p.arrivals_since_last for n, p in observation.profiles.items()}
        )
        reported = self._pending.popleft()
        profiles = {
            name: replace(seen, arrivals_since_last=reported.get(name))
            for name, seen in observation.profiles.items()
        }
        return self._policy.decide(replace(observation, profiles=profiles))
