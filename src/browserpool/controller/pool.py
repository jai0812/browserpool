"""Shared arithmetic for keeping a warm pool at a target size.

Every policy uses the same planner, so policies differ only in how they choose the target.
"""

from bisect import bisect_left, insort
from collections import deque
from dataclasses import dataclass
from math import ceil

from browserpool.config import US
from browserpool.schemas import Decision, ProfileObservation

RECENT_BOOTS = 100


@dataclass(frozen=True, slots=True)
class PoolSettings:
    interval_us: int
    cooldown_us: int = 120 * US
    dispatch_margin_us: int = 300_000
    boot_quantile: float = 0.95
    bootstrap_boot_us: int = 8 * US
    """Assumed slow-boot time until enough real boots have been seen."""


class BootEstimate:
    """How long boots take and how often they fail, from recent observed boots only."""

    def __init__(self, settings: PoolSettings) -> None:
        self._settings = settings
        self._times: deque[int] = deque()
        self._ordered: list[int] = []  # The same boot times, kept sorted.
        self._failed: deque[int] = deque(maxlen=RECENT_BOOTS)
        self._slow_us = settings.bootstrap_boot_us

    def update(self, seen: ProfileObservation) -> None:
        self._failed.extend([1] * seen.boot_failures_since_last)
        if not seen.boots_completed_us:
            return
        self._failed.extend([0] * len(seen.boots_completed_us))
        for boot_us in seen.boots_completed_us:
            self._times.append(boot_us)
            insort(self._ordered, boot_us)
            if len(self._times) > RECENT_BOOTS:
                del self._ordered[bisect_left(self._ordered, self._times.popleft())]
        size = len(self._ordered)
        if size >= 20:
            self._slow_us = self._ordered[ceil(self._settings.boot_quantile * size) - 1]

    @property
    def lead_us(self) -> int:
        """Time from noticing a need to having a connected browser, for a slow boot."""
        return self._slow_us + self._settings.interval_us + self._settings.dispatch_margin_us

    def expected_ready(self, boot_ages_us: tuple[int, ...]) -> int:
        """Boots under way that should succeed within the lead time.

        Boots older than the lead time look stuck, so they are not counted. The expected
        number of successes is rounded to the nearest whole browser. Rounding down would
        treat a single healthy boot as zero and launch it again at every decision.
        """
        moving = sum(age <= self.lead_us for age in boot_ages_us)
        success = 1 - sum(self._failed) / len(self._failed) if self._failed else 1.0
        return int(moving * success + 0.5)


class WarmPool:
    """Turns a target inventory into launches and retirements for one profile.

    It launches at once. It retires only the surplus that went unused for the whole cooldown.
    """

    def __init__(self, settings: PoolSettings) -> None:
        self.boots = BootEstimate(settings)
        self._window = settings.cooldown_us // settings.interval_us + 1
        self._surplus: deque[int] = deque(maxlen=self._window)

    def plan(self, seen: ProfileObservation, inventory: int, reason: str) -> Decision:
        """`inventory` is the spare stock wanted on top of the requests already waiting."""
        supply = seen.ready + self.boots.expected_ready(seen.boot_ages_us)
        surplus = supply - inventory - seen.queued
        self._surplus.append(surplus)
        if surplus < 0:
            return Decision(launch=-surplus, reason=reason)
        unused = min(self._surplus) if len(self._surplus) == self._window else 0
        retire = min(unused, seen.ready)
        if retire <= 0:
            return Decision(reason=reason)
        self._surplus = deque((s - retire for s in self._surplus), maxlen=self._window)
        return Decision(retire=retire, reason=reason)
