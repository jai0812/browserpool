"""Comparisons between policies that ended up at different service levels."""

from dataclasses import dataclass

import pytest

from browserpool.evaluation.summary import cost_at, equal_service, head_to_head


@dataclass(frozen=True)
class Result:
    policy: str
    cost_usd: float
    ready_within_1s: int = 990
    settings: str = "{}"
    seed: int = 1
    scenario: str = "s"
    eligible_1s: int = 1000


def test_cost_is_interpolated_on_the_logarithm_of_the_share_missed() -> None:
    # Misses of 10% and 0.1%: 1% lies exactly halfway on a logarithmic scale.
    assert cost_at([(10, 0.9), (20, 0.999)], 0.99) == pytest.approx(15)
    assert cost_at([(10, 0.9), (20, 0.99)], 0.99) == pytest.approx(20)


def test_dominated_options_do_not_count() -> None:
    assert cost_at([(10, 0.9), (15, 0.8), (20, 0.999)], 0.99) == pytest.approx(15)


def test_levels_outside_the_options_have_no_answer() -> None:
    assert cost_at([(10, 0.9), (20, 0.98)], 0.99) is None
    assert cost_at([(10, 0.995), (20, 0.999)], 0.99) is None
    assert cost_at([], 0.99) is None


def test_equal_service_pools_seeds_and_subtracts_cold_start() -> None:
    rows = [
        Result(p, c, r, s, seed)
        for seed in (1, 2)
        for p, c, r, s in (
            ("cold", 5, 100, "{}"),
            ("fixed", 15, 900, '{"target": 1}'),
            ("fixed", 25, 999, '{"target": 2}'),
            ("predictive_point", 15, 990, '{"model": "a"}'),
            ("predictive_point", 10, 900, '{"model": "a", "safety": 0}'),
        )
    ]
    result = equal_service(rows, 0.99)
    assert result["s", "fixed"] == pytest.approx(2 * 15)
    assert result["s", "predictive_point/a"] == pytest.approx(2 * 10)


def test_head_to_head_reports_both_percentages_and_every_seed() -> None:
    rows = [
        Result(p, c, seed=seed)
        for seed, costs in ((1, (100, 120, 110)), (2, (100, 120, 122)))
        for p, c in zip(("cold", "fixed", "predictive_point"), costs, strict=True)
    ]
    result = head_to_head(rows, "s", "fixed", "predictive_point")
    assert result.change == pytest.approx(-8 / 40)
    assert result.total_change == pytest.approx(-8 / 240)
    assert result.seed_changes == pytest.approx((-0.5, 0.1))
