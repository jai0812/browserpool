"""T38-T46: exact costs and honest denominators."""

import numpy as np
import pytest
from builders import Request, ScriptedPolicy, make_config, make_profile, make_trace, run, warm

from browserpool.config import Costs
from browserpool.evaluation.metrics import pooled_quantiles_s, ready_latency_us, summarize
from browserpool.schemas import Decision

ONE_BROWSER = 120 / 3600 * 0.04 + 0.001


def test_t38_the_worked_example_from_the_specification() -> None:
    trace, config = make_trace([Request(50)]), make_config()
    result = run(trace, config, warm(1))
    assert result.total.state_us == ((20_000_000, 30_000_000, 60_000_000, 10_000_000),)
    summary = summarize(trace, result, config)
    assert summary.total_cost_usd == pytest.approx(0.002333333, abs=1e-9)
    assert summary.cost_per_ready_usd == summary.total_cost_usd


def test_t39_overlapping_browsers_integrate_exactly() -> None:
    trace, config = make_trace([Request(50), Request(50.000001)]), make_config()
    result = run(trace, config, warm(2))
    assert result.total.state_us == ((40_000_000, 60_000_001, 120_000_000, 20_000_000),)
    assert summarize(trace, result, config).total_cost_usd == pytest.approx(2 * ONE_BROWSER)


def test_t40_drain_costs_are_included_and_shown_separately() -> None:
    trace, config = make_trace([Request(50)], horizon_s=100), make_config()
    result = run(trace, config, warm(1))
    summary = summarize(trace, result, config)
    assert result.before_horizon.state_us == ((20_000_000, 30_000_000, 50_000_000, 0),)
    assert summary.drain_cost_usd == pytest.approx(20 / 3600 * 0.04)
    assert summary.total_cost_usd == pytest.approx(ONE_BROWSER)


def test_t41_state_times_equal_the_sum_of_lifetimes() -> None:
    requests = [Request(i * 7.5, dwell_s=11 + i) for i in range(30)]
    result = run(make_trace(requests))
    expected = sum(20 + 11 + i + 10 for i in range(30))
    busy_and_overheads = sum(result.total.state_us[0]) - result.total.state_us[0][1]
    assert busy_and_overheads == expected * 1_000_000


def test_t42_each_launch_is_charged_once_even_when_it_fails() -> None:
    config = make_config(
        make_profile(boot_failure_probability=1.0),
        costs=Costs(usd_per_launch=1, provisioning_usd_per_hour=0),
    )
    trace = make_trace([Request(0, deadline_s=30)])
    result = run(trace, config)
    assert result.boot_failures == 2
    assert summarize(trace, result, config).cost_usd["launches"] == 2


def test_t42_prices_scale_with_the_profile() -> None:
    trace = make_trace([Request(50)])
    costs = [
        summarize(trace, run(trace, config, warm(1)), config)
        for config in (make_config(), make_config(make_profile(price_factor=3)))
    ]
    assert costs[1].cost_usd["busy"] == pytest.approx(3 * costs[0].cost_usd["busy"])
    assert costs[1].cost_usd["launches"] == costs[0].cost_usd["launches"]


def test_t43_ratios_are_undefined_without_successes() -> None:
    config = make_config()
    empty = make_trace([])
    summary = summarize(empty, run(empty, config, warm(1)), config)
    assert summary.total_cost_usd > 0
    assert summary.cost_per_ready_usd is None
    assert summary.share_within_1s is None
    assert summary.ready_latency_s is None


def test_t44_warm_hits_use_every_eligible_request() -> None:
    trace, config = make_trace([Request(100)] * 4), make_config()
    assert summarize(trace, run(trace, config, warm(1)), config).warm_hit_share == 0.25


def test_t45_timeouts_and_rejections_count_as_misses() -> None:
    config = make_config(max_queue=1)
    trace = make_trace([Request(100), Request(100, deadline_s=5), Request(100, deadline_s=5)])
    summary = summarize(trace, run(trace, config, warm(1)), config)
    assert summary.dispositions["timeout"] == summary.dispositions["rejected"] == 1
    assert summary.share_within_1s == summary.share_by_deadline == pytest.approx(1 / 3)


def test_t45_a_slow_policy_cannot_shrink_its_denominator() -> None:
    # This client waits 5 s and then leaves. That is a miss for a cold pool, not an exclusion.
    trace, config = (
        make_trace([Request(100, cancel_s=5), Request(100, cancel_s=0.5)]),
        make_config(),
    )
    cold = summarize(trace, run(trace, config), config)
    fast = summarize(trace, run(trace, config, warm(2)), config)
    assert cold.eligible_1s == fast.eligible_1s == 1
    assert (cold.ready_within_1s, fast.ready_within_1s) == (0, 1)


def test_t46_pooled_quantiles_are_not_averages_of_quantiles() -> None:
    busy, quiet = np.full(99, 1_000_000), np.array([100_000_000])
    pooled = pooled_quantiles_s([busy, quiet], [0.5])
    assert pooled == [1.0]
    assert np.mean([np.median(busy), np.median(quiet)]) / 1e6 == 50.5


def test_latency_covers_only_ready_requests() -> None:
    trace = make_trace([Request(0, deadline_s=5), Request(0)])
    assert ready_latency_us(trace, run(trace)).tolist() == [20_000_000]


def test_a_policy_that_does_nothing_costs_nothing() -> None:
    trace, config = make_trace([]), make_config()
    result = run(trace, config, ScriptedPolicy({0: Decision()}))
    assert summarize(trace, result, config).total_cost_usd == 0
