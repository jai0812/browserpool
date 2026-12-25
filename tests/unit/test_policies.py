"""T64-T72: conventional policies, and what they do when metrics are flawed."""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from builders import (
    SETTINGS,
    TICK,
    Request,
    ScriptedPolicy,
    ask,
    make_config,
    make_profile,
    make_trace,
    ready_s,
    run,
    seen,
)

from browserpool.config import Telemetry, TelemetryGap
from browserpool.controller.baselines import (
    FixedPolicy,
    ReactivePolicy,
    ScheduledPolicy,
    TargetTrackingPolicy,
)
from browserpool.controller.calendar import DemandHistory, slot_at
from browserpool.controller.cold import ColdStartPolicy
from browserpool.controller.pool import WarmPool
from browserpool.controller.specs import POLICY_SPEC, build_policy
from browserpool.controller.telemetry import DelayedTelemetry
from browserpool.schemas import Observation


def test_t64_cold_start_never_keeps_spares() -> None:
    result = run(make_trace([Request(i * 50.0) for i in range(5)]), policy=ColdStartPolicy())
    assert result.total.state_us[0][1] == 0
    assert result.emergency_launches == 5


def test_t65_a_fixed_pool_refills_after_use() -> None:
    policy = FixedPolicy(SETTINGS, target=3)
    result = run(make_trace([Request(100), Request(100), Request(200)]), policy=policy)
    assert result.warm_hit.tolist() == [1, 1, 1]
    assert result.emergency_launches == 0
    assert [c.admitted_launches for c in result.controls] == [3, 2, 1]


def test_t66_reactive_grows_at_once_and_shrinks_only_after_calm() -> None:
    policy = ReactivePolicy(SETTINGS, low_ready=0.5, grow=2.0, calm_s=60)
    assert ask(policy, 0, seen(queued=2)).launch == 4  # target 1 -> 2, plus 2 waiting
    assert ask(policy, 1, seen(boots=2)).launch == 0  # the increase is still booting
    assert ask(policy, 2, seen(ready=0)).launch == 4  # pressure again: target 2 -> 4
    reasons = [ask(policy, t, seen(ready=4)).reason for t in range(3, 8)]
    assert reasons == ["hold", "hold", "hold", "calm", "hold"]


def test_t67_tracking_covers_the_lead_time_and_follows_changes() -> None:
    policy = TargetTrackingPolicy(SETTINGS, half_life_s=15, safety=0, buffer=0)
    # Lead time is 8 s boot + 15 s cadence + 0.3 s margin, or 1.5533 intervals.
    assert ask(policy, 1, seen(arrivals=10)).launch == 16
    # With a half-life of one tick the weights are 1/3 and 2/3, so the rate becomes 10 / 3.
    assert ask(policy, 2, seen(arrivals=0)).launch == 6
    slow = seen(arrivals=0, completed=(40_000_000,) * 20)
    # Rate 10 / 7 over a lead time of 40 + 15 + 0.3 s.
    assert ask(policy, 3, slow).launch == 6


def test_t67_a_safety_reserve_grows_with_the_square_root() -> None:
    plain = TargetTrackingPolicy(SETTINGS, half_life_s=60, safety=0, buffer=0)
    safe = TargetTrackingPolicy(SETTINGS, half_life_s=60, safety=2, buffer=0)
    mean = 100 * 23.3 / 15
    assert ask(plain, 1, seen(arrivals=100)).launch == 156
    assert ask(safe, 1, seen(arrivals=100)).launch == int(np.ceil(mean + 2 * mean**0.5))


def test_t68_boots_under_way_are_counted_but_stuck_ones_are_not() -> None:
    pool = WarmPool(SETTINGS)
    assert pool.plan(seen(boots=3), 5, "").launch == 2
    assert pool.plan(seen(boots=3, boot_age_us=60_000_000), 5, "").launch == 5


def test_t68_frequent_failures_discount_boots() -> None:
    pool = WarmPool(SETTINGS)
    pool.boots.update(seen(completed=(2_000_000,) * 5, failures=5))
    assert pool.boots.expected_ready((0,) * 10) == 5
    healthy = WarmPool(SETTINGS)
    healthy.boots.update(seen(completed=(2_000_000,) * 199, failures=1))
    assert healthy.boots.expected_ready((0,)) == 1  # One good boot is not rounded away.


def test_t69_the_worked_example_from_the_specification() -> None:
    # Forecast 12 and reserve 1; 3 waiting, 2 ready and 4 booting. Target 16, so launch 10.
    decision = WarmPool(SETTINGS).plan(seen(ready=2, boots=4, queued=3), 12 + 1, "example")
    assert decision.launch == 10


def test_t69_waiting_requests_are_not_supplied_twice() -> None:
    # Three wait and the emergency path has already started three boots for them.
    assert WarmPool(SETTINGS).plan(seen(boots=3, queued=3), 0, "").launch == 0


def test_t70_nothing_launches_beyond_capacity() -> None:
    config = make_config(max_instances=4)
    result = run(make_trace([]), config, FixedPolicy(SETTINGS, target=50))
    assert result.peak_resident == 4
    assert result.controls[0].requested_launches == 50
    assert result.controls[0].admitted_launches == 4


def test_t70_an_unreachable_target_does_not_keep_growing() -> None:
    policy = ReactivePolicy(SETTINGS, low_ready=0.5, grow=2.0, calm_s=60)
    launches = [ask(policy, tick, seen(queued=5, free=0)).launch for tick in range(50)]
    assert max(launches) <= 7


def test_t71_retirement_waits_for_a_whole_cooldown() -> None:
    pool = WarmPool(SETTINGS)  # A cooldown of four ticks spans five observations.
    surplus = [5, 5, 2, 5, 5, 5, 5, 5]
    retired = [pool.plan(seen(ready=10 + s), 10, "").retire for s in surplus]
    assert retired == [0, 0, 0, 0, 2, 0, 0, 3]


@pytest.mark.parametrize(
    "policy",
    [
        {"kind": "fixed", "target": 6},
        {"kind": "reactive", "low_ready": 0.5, "grow": 2.0, "calm_s": 300},
        {"kind": "target_tracking", "half_life_s": 300, "safety": 2},
    ],
    ids=lambda p: p["kind"],
)
def test_t71_steady_demand_does_not_cause_oscillation(policy: dict[str, object]) -> None:
    requests = [Request(i * 5.0, dwell_s=30) for i in range(1440)]
    trace = make_trace(requests, horizon_s=7200)
    built = build_policy(POLICY_SPEC.validate_python(policy), 15, None)
    result = run(trace, make_config(make_profile(boot_s=4)), built)
    # Every browser serves one request, so anything far above one launch each is churn.
    assert sum(result.total.launches) < 1.05 * len(requests)
    late = result.ready_us[720:] - trace.arrival_us[720:]
    assert np.mean(late <= 1_000_000) > 0.95


def test_t72_tracking_holds_its_estimate_when_counts_are_missing() -> None:
    policy = TargetTrackingPolicy(SETTINGS, half_life_s=15, safety=0, buffer=0)
    before = ask(policy, 1, seen(arrivals=10)).launch
    held = ask(policy, 2, seen(arrivals=None))
    assert (held.launch, held.reason) == (before, "tracking-held")


def test_t72_delay_and_gaps_change_what_a_policy_sees_not_pool_state() -> None:
    inner = ScriptedPolicy()
    telemetry = Telemetry(delay_s=20, gaps=(TelemetryGap(start_s=31, end_s=32),))
    policy = DelayedTelemetry(inner, telemetry, TICK)
    for tick in range(7):
        policy.decide(Observation(tick * TICK, 100, {"standard": seen(ready=tick, arrivals=tick)}))
    views = [o.profiles["standard"] for o in inner.seen]
    # A 20 s delay is two ticks. The count for 30-45 s (tick 3) is lost.
    assert [v.arrivals_since_last for v in views] == [None, None, 0, 1, 2, None, 4]
    assert [v.ready for v in views] == list(range(7))


def history(
    day_counts: Mapping[int, Mapping[int, int]], days: int, **changes: object
) -> DemandHistory:
    """Build demand from {day: {bin of day: count}}, starting on a Monday, in UTC."""
    per_day = 86_400 // 15
    counts = np.zeros(days * per_day, dtype=np.int64)
    for day, bins in day_counts.items():
        for index, count in bins.items():
            counts[day * per_day + index] = count
    start = datetime(2026, 2, 2, tzinfo=UTC)
    values: dict[str, object] = {
        "start": start,
        "replay_start": start + timedelta(days=days),
        "timezone": "UTC",
        "bin_us": TICK,
        "counts": {"standard": counts},
        "observed": np.ones(len(counts), dtype=np.bool_),
        **changes,
    }
    return DemandHistory(**values)  # type: ignore[arg-type]


def test_scheduled_learns_weekday_slots_and_prepares_ahead() -> None:
    nine = 9 * 240  # Bin index of 09:00.
    past = history({d: {nine: 40} for d in range(5)}, days=7)
    policy = ScheduledPolicy(SETTINGS, past, quantile=1.0, scale=1.0, buffer=0)

    def wanted(day: int, clock: float) -> int:
        now = round((day * 24 + clock) * 3600 * 1_000_000)
        observation = Observation(now, 100, {"standard": seen()})
        return policy.decide(observation)["standard"].launch

    assert wanted(0, 9.0) == 40
    assert wanted(0, 9 - 1 / 60) == 40  # The slot before covers demand within the lead time.
    assert wanted(0, 8.5) == 0
    assert wanted(5, 9.0) == 0  # Saturday


def test_scheduled_quantile_ignores_rare_days() -> None:
    noon = 12 * 240
    past = history({d: {noon: 100 if d == 0 else 10} for d in range(5)}, days=5)
    observation = Observation(12 * 3600 * 1_000_000, 100, {"standard": seen()})

    def launch(quantile: float) -> int:
        return (
            ScheduledPolicy(SETTINGS, past, quantile, 1.0, 0).decide(observation)["standard"].launch
        )

    assert (launch(0.5), launch(1.0)) == (10, 100)


def test_scheduled_skips_unobserved_history() -> None:
    noon = 12 * 240
    past = history({d: {noon: 10} for d in range(5)}, days=5)
    observed = past.observed.copy()
    observed[4 * 5760 + noon - 50 : 4 * 5760 + noon + 50] = False
    partial = history({d: {noon: 10} for d in range(4)}, days=5, observed=observed)
    observation = Observation(12 * 3600 * 1_000_000, 100, {"standard": seen()})
    # Without the mask, the lost day would look like a day with no demand.
    decision = ScheduledPolicy(SETTINGS, partial, 0.0, 1.0, 0).decide(observation)
    assert decision["standard"].launch == 10


def test_history_must_end_before_the_replay() -> None:
    with pytest.raises(ValueError, match="before the replay"):
        history({}, days=2, replay_start=datetime(2026, 2, 3, tzinfo=UTC))
    with pytest.raises(ValueError, match="history"):
        build_policy(
            POLICY_SPEC.validate_python({"kind": "scheduled", "quantile": 1, "buffer": 0}), 15, None
        )


def test_slots_follow_local_time_through_daylight_saving() -> None:
    start = datetime(2026, 3, 7, 14, 0, tzinfo=UTC)  # Saturday, 09:00 in New York
    assert slot_at(start, "America/New_York", 0) == (1, 9 * 12)
    # Two days later the clocks have changed, so the same UTC time is 10:00 on Monday.
    assert slot_at(start, "America/New_York", 48 * 3600 * 1_000_000) == (0, 10 * 12)


def test_policies_do_not_share_state_between_profiles() -> None:
    policy = TargetTrackingPolicy(SETTINGS, half_life_s=60, safety=0, buffer=0)
    view = {"standard": seen(arrivals=30), "heavy": seen(arrivals=0)}
    decisions = policy.decide(Observation(TICK, 100, view))
    assert decisions["standard"].launch > 0
    assert decisions["heavy"].launch == 0


def test_a_warm_pool_beats_cold_start_in_the_engine() -> None:
    trace = make_trace([Request(100)])
    assert ready_s(run(trace, policy=FixedPolicy(SETTINGS, 1))) == [100]
    assert ready_s(run(trace)) == [120]


def test_recent_boot_quantile_matches_a_full_sort() -> None:
    pool = WarmPool(SETTINGS)
    rng = np.random.default_rng(3)
    times = rng.integers(1, 50, 500) * 1_000_000  # Small range, so that ties are common.
    for index, boot_us in enumerate(times.tolist(), start=1):
        pool.boots.update(seen(completed=(boot_us,)))
        if index >= 20:
            recent = np.sort(times[max(0, index - 100) : index])
            slow = int(recent[int(np.ceil(0.95 * len(recent))) - 1])
            assert pool.boots.lead_us == slow + TICK + 300_000
