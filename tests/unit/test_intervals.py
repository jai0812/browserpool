"""Intervals from few seeds, and the claims they allow."""

import numpy as np
import pytest

from browserpool.evaluation.intervals import Interval, seed_interval, verdict


def test_interval_matches_a_worked_example() -> None:
    # Mean 3, standard deviation sqrt(2.5), t(0.975, 4 degrees of freedom) = 2.776.
    result = seed_interval([1, 2, 3, 4, 5], 0.95)
    assert result.mean == 3
    assert result.high - 3 == pytest.approx(2.776445 * (2.5 / 5) ** 0.5, rel=1e-6)
    assert result.low == pytest.approx(6 - result.high)
    assert result.count == 5


@pytest.mark.parametrize("confidence", [0.95, 1 - 0.05 / 3])
def test_intervals_from_ten_seeds_cover_a_known_effect_as_often_as_stated(
    confidence: float,
) -> None:
    rng = np.random.default_rng(0)
    trials = 4000
    hits = 0
    for sample in rng.normal(-0.13, 0.05, (trials, 10)):
        interval = seed_interval(sample.tolist(), confidence)
        hits += interval.low <= -0.13 <= interval.high
    assert hits / trials == pytest.approx(confidence, abs=0.012)


def test_no_effect_is_rarely_called_a_saving() -> None:
    rng = np.random.default_rng(1)
    found = [
        seed_interval(sample.tolist(), 0.95).high < 0 for sample in rng.normal(0, 0.05, (4000, 10))
    ]
    assert np.mean(found) == pytest.approx(0.025, abs=0.01)


@pytest.mark.parametrize(("values", "confidence"), [([1.0], 0.95), ([1.0, 2.0], 1.0)])
def test_impossible_intervals_are_refused(values: list[float], confidence: float) -> None:
    with pytest.raises(ValueError, match=r"at least two|between 0 and 1"):
        seed_interval(values, confidence)


def span(low: float, high: float) -> Interval:
    return Interval((low + high) / 2, low, high, 10)


@pytest.mark.parametrize(
    ("chosen", "equal", "drop", "expected"),
    [
        (span(-0.4, -0.3), span(-0.35, -0.2), 0, "cheaper, goal met"),
        (span(-0.4, -0.3), span(-0.2, -0.1), 0, "cheaper"),
        (span(-0.16, -0.14), span(-0.2, -0.16), 0, "cheaper"),
        (span(-0.4, -0.3), span(-0.1, 0.1), 0, "cheaper only as tuned"),
        (span(0.01, 0.1), span(-0.2, -0.1), 0, "cheaper only at equal service"),
        (span(-0.1, 0.1), span(-0.1, 0.1), 0, "no clear difference"),
        (span(0.1, 0.2), span(0.1, 0.2), 0, "dearer"),
        (span(-0.01, -0.005), span(-0.019, -0.01), 0, "practically the same"),
        (span(-0.01, -0.005), span(-0.03, -0.01), 0, "cheaper"),
        (span(-0.4, -0.3), span(-0.4, -0.3), 0.006, "not acceptable: service too low"),
        (span(-0.4, -0.3), None, 0, "not settled: equal service not reached"),
    ],
)
def test_claims_need_both_comparisons(
    chosen: Interval, equal: Interval | None, drop: float, expected: str
) -> None:
    assert verdict(chosen, equal, 0.15, 0.02, drop, 0.005) == expected
