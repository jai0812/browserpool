"""P1 to P4: conventional policies that do not use a trained model."""

from collections.abc import Mapping
from math import ceil, exp, log, sqrt

import numpy as np
from numpy.typing import NDArray

from browserpool.config import US
from browserpool.controller.calendar import SLOT_S, DemandHistory, local_slots, slot_at
from browserpool.controller.pool import PoolSettings, WarmPool
from browserpool.schemas import Decision, Observation, ProfileObservation


class _PerProfile:
    """Runs the same rule separately for each profile."""

    def __init__(self, settings: PoolSettings) -> None:
        self._settings = settings
        self._pools: dict[str, WarmPool] = {}

    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        decisions = {}
        for name, seen in observation.profiles.items():
            pool = self._pools.setdefault(name, WarmPool(self._settings))
            pool.boots.update(seen)
            inventory, reason = self._inventory(name, seen, pool, observation.now_us)
            decisions[name] = pool.plan(seen, inventory, reason)
        return decisions

    def _inventory(
        self, name: str, seen: ProfileObservation, pool: WarmPool, now_us: int
    ) -> tuple[int, str]:
        raise NotImplementedError


class FixedPolicy(_PerProfile):
    """P1: always keep the same number of spare browsers."""

    def __init__(self, settings: PoolSettings, target: int) -> None:
        super().__init__(settings)
        self._target = target

    def _inventory(
        self, name: str, seen: ProfileObservation, pool: WarmPool, now_us: int
    ) -> tuple[int, str]:
        return self._target, "fixed"


class ReactivePolicy(_PerProfile):
    """P2: grow the pool under pressure and shrink it after a calm period.

    Pressure means that requests are waiting or that the spare share is below `low_ready`.
    Growth is immediate. The pool shrinks by a fifth after `calm_s` with no pressure.
    """

    SHRINK = 0.8

    def __init__(
        self, settings: PoolSettings, low_ready: float, grow: float, calm_s: float, floor: int = 1
    ) -> None:
        super().__init__(settings)
        self._low_ready = low_ready
        self._grow = grow
        self._calm_us = round(calm_s * US)
        self._floor = floor
        self._target: dict[str, int] = {}
        self._calm_since: dict[str, int] = {}

    def _inventory(
        self, name: str, seen: ProfileObservation, pool: WarmPool, now_us: int
    ) -> tuple[int, str]:
        target = self._target.setdefault(name, self._floor)
        calm_since = self._calm_since.setdefault(name, now_us)
        if seen.queued > 0 or seen.ready < self._low_ready * target:
            # Do not grow again while the last increase is still booting.
            if pool.boots.expected_ready(seen.boot_ages_us) + seen.ready < target + seen.queued:
                target = max(target + 1, ceil(target * self._grow))
            self._calm_since[name] = now_us
            reason = "pressure"
        elif now_us - calm_since >= self._calm_us:
            target = max(self._floor, int(target * self.SHRINK))
            self._calm_since[name] = now_us
            reason = "calm"
        else:
            reason = "hold"
        # The engine cannot supply more than this, so a larger target would only delay shrinking.
        self._target[name] = min(target, max(self._floor, seen.ready + seen.free_slots + 1))
        return self._target[name], reason


class TargetTrackingPolicy(_PerProfile):
    """P3: cover recent average demand over the lead time, plus a safety reserve.

    With Poisson demand of mean m during the lead time, the standard deviation is sqrt(m), so
    `safety` is a number of standard deviations.
    """

    def __init__(
        self, settings: PoolSettings, half_life_s: float, safety: float, buffer: int = 1
    ) -> None:
        super().__init__(settings)
        self._keep = exp(-log(2) * settings.interval_us / (half_life_s * US))
        self._safety = safety
        self._buffer = buffer
        self._weighted: dict[str, tuple[float, float]] = {}

    def _inventory(
        self, name: str, seen: ProfileObservation, pool: WarmPool, now_us: int
    ) -> tuple[int, str]:
        total, weight = self._weighted.get(name, (0.0, 0.0))
        reason = "tracking"
        if seen.arrivals_since_last is None:
            reason = "tracking-held"  # Keep the last estimate; missing is not zero.
        elif now_us > 0:
            total = total * self._keep + seen.arrivals_since_last
            weight = weight * self._keep + 1
            self._weighted[name] = total, weight
        # Dividing by the weight removes the bias of an average that starts from nothing.
        per_interval = total / weight if weight else 0.0
        mean = per_interval * pool.boots.lead_us / self._settings.interval_us
        return ceil(mean + self._safety * sqrt(mean)) + self._buffer, reason


class ScheduledPolicy(_PerProfile):
    """P4: a timetable learned from training days.

    Each day is split into short local-time slots, separately for weekdays and weekends. For
    a slot, the pool covers the busiest lead-time window seen in that slot on a chosen share
    of training days, multiplied by `scale`. The timetable never uses demand from after the
    training period.
    """

    def __init__(
        self,
        settings: PoolSettings,
        history: DemandHistory,
        quantile: float,
        scale: float,
        buffer: int,
    ) -> None:
        super().__init__(settings)
        self._history = history
        self._buffer = buffer
        lead_us = settings.bootstrap_boot_us + settings.interval_us + settings.dispatch_margin_us
        self._timetable = {
            name: scale * _busiest_by_slot(history, counts, lead_us, quantile)
            for name, counts in history.counts.items()
        }

    def _inventory(
        self, name: str, seen: ProfileObservation, pool: WarmPool, now_us: int
    ) -> tuple[int, str]:
        weekend, slot = slot_at(self._history.replay_start, self._history.timezone, now_us)
        return ceil(self._timetable[name][weekend, slot]) + self._buffer, "timetable"


def _busiest_by_slot(
    history: DemandHistory, counts: NDArray[np.int64], lead_us: int, quantile: float
) -> NDArray[np.float64]:
    bins = ceil(lead_us / history.bin_us)
    if len(counts) < bins:
        raise ValueError("the training history is shorter than one lead time")
    cumulative = np.concatenate([[0], np.cumsum(counts)])
    missing = np.concatenate([[0], np.cumsum(~history.observed)])
    windows = cumulative[bins:] - cumulative[:-bins]
    complete = missing[bins:] == missing[:-bins]
    weekend, slot, day = local_slots(history.start, history.timezone, len(windows), history.bin_us)

    # Busiest window for every (day, slot), then a quantile over days of the same kind.
    slots = 24 * 3600 // SLOT_S
    peak = np.full((int(day[-1]) + 1, slots), -1, dtype=np.int64)
    np.maximum.at(peak, (day[complete], slot[complete]), windows[complete])
    kind = np.zeros(len(peak), dtype=np.int64)
    kind[day] = weekend
    table = np.zeros((2, slots))
    for group in (0, 1):
        rows = peak[kind == group]
        for column in range(slots if len(rows) else 0):
            seen = rows[:, column][rows[:, column] >= 0]
            # "higher" picks a value that really occurred, erring towards more capacity.
            table[group, column] = np.quantile(seen, quantile, method="higher") if len(seen) else 0
    if not np.any(kind == 1):
        table[1] = table[0]
    if not np.any(kind == 0):
        table[0] = table[1]
    return table
