"""Confidence intervals from independent demand seeds, and what they allow us to claim."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import sqrt
from statistics import fmean, stdev

from scipy.stats import t as student_t


@dataclass(frozen=True, slots=True)
class Interval:
    mean: float
    low: float
    high: float
    count: int


def seed_interval(changes: Sequence[float], confidence: float) -> Interval:
    """Student's t interval for the mean of one value per seed.

    Whole seeds are the only independent units here: requests and days within one share the
    same surges, so counting them separately would make the interval too narrow.
    """
    if len(changes) < 2:
        raise ValueError("an interval needs at least two seeds")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    mean, size = fmean(changes), len(changes)
    margin = float(student_t.ppf((1 + confidence) / 2, size - 1)) * stdev(changes) / sqrt(size)
    return Interval(mean, mean - margin, mean + margin, size)


def verdict(
    chosen: Interval,
    equal: Interval | None,
    goal: float,
    negligible: float,
    service_drop: float,
    largest_drop: float,
) -> str:
    """Turn two intervals for the change in cost into a claim fixed in advance.

    `chosen` compares the policies as they were tuned, `equal` at the same service. A claim
    needs both, so that neither a drop in service nor the choice of settings can explain it.
    """
    if equal is None:
        return "not settled: equal service not reached"
    if service_drop > largest_drop:
        return "not acceptable: service too low"
    if all(-negligible < x < negligible for i in (chosen, equal) for x in (i.low, i.high)):
        return "practically the same"
    if max(chosen.high, equal.high) < 0:
        return "cheaper, goal met" if max(chosen.high, equal.high) <= -goal else "cheaper"
    if min(chosen.low, equal.low) > 0:
        return "dearer"
    if equal.high < 0:
        return "cheaper only at equal service"
    if chosen.high < 0:
        return "cheaper only as tuned"
    return "no clear difference"
