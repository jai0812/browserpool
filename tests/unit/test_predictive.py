"""T73-T75: policies that use forecasts, and what they do when a forecast cannot be trusted."""

from dataclasses import replace
from math import ceil, sqrt

import numpy as np
import pytest
from builders import SETTINGS, TICK, ask, seen

from browserpool.controller.baselines import TargetTrackingPolicy
from browserpool.controller.forecast import ForecastTape, ProfileForecast
from browserpool.controller.predictive import (
    PointDemand,
    PredictivePolicy,
    QuantileDemand,
    fallback_policy,
)
from browserpool.controller.specs import POLICY_SPEC, build_policy
from browserpool.schemas import Decision, Policy

LEAD_S = 8 + 15 + 0.3
LEVELS = (0.5, 0.8, 0.9, 0.95, 0.99)


def tape(per_15s: float = 6.0, ticks: int = 100) -> ForecastTape:
    """A steady forecast whose mean grows in proportion to the horizon."""
    horizons = np.array([1, 2, 4, 8])
    mean = np.tile(per_15s * horizons, (ticks, 1)).astype(np.float64)
    spread = np.array([0.5, 2, 3, 4, 6])
    return ForecastTape(
        interval_us=TICK,
        horizons_us=tuple(int(h) * TICK for h in horizons),
        levels=LEVELS,
        profiles={
            "standard": ProfileForecast(
                mean=mean,
                quantiles=mean[:, :, None] + spread,
                fresh=np.ones(ticks, dtype=np.bool_),
                drifted=np.zeros(ticks, dtype=np.bool_),
            )
        },
    )


def changed(base: ForecastTape, **changes: object) -> ForecastTape:
    profile = replace(base.profiles["standard"], **changes)  # type: ignore[arg-type]
    return replace(base, profiles={"standard": profile})


def point(forecast: ForecastTape | None, safety: float = 1, guard: bool = True) -> PredictivePolicy:
    return PredictivePolicy(SETTINGS, forecast, PointDemand(safety, buffer=0), guard=guard)


def test_point_policy_covers_forecast_demand_over_the_lead_time() -> None:
    mean = 6 * LEAD_S / 15
    decision = ask(point(tape()), 1, seen())
    assert decision == Decision(launch=ceil(mean + sqrt(mean)), reason="forecast")


def test_point_policy_equals_target_tracking_when_the_forecast_is_its_average() -> None:
    """The two differ only in where the expected demand comes from."""
    tracking = TargetTrackingPolicy(SETTINGS, half_life_s=300, safety=2, buffer=0)
    predictive = point(tape(6.0), safety=2)
    ready = 0
    for tick in range(1, 30):
        now = seen(ready=ready, arrivals=6)
        first, second = ask(tracking, tick, now), ask(predictive, tick, now)
        assert (first.launch, first.retire) == (second.launch, second.retire)
        ready += first.launch - 1


def test_point_policy_prepares_before_demand_arrives() -> None:
    base = tape(1.0)
    mean = base.profiles["standard"].mean.copy()
    mean[10:] *= 10
    policy = point(changed(base, mean=mean))
    assert ask(policy, 9, seen(arrivals=1)).launch < 5
    assert ask(policy, 10, seen(arrivals=1)).launch > 15


@pytest.mark.parametrize("level", LEVELS)
def test_quantile_policy_uses_whole_request_quantiles(level: float) -> None:
    policy = PredictivePolicy(SETTINGS, tape(), QuantileDemand(level, buffer=1))
    smoothed = 6 * LEAD_S / 15 + (0.5, 2, 3, 4, 6)[LEVELS.index(level)]
    assert ask(policy, 1, seen()).launch == ceil(smoothed - 1) + 1


def test_quantile_levels_between_and_beyond_the_model_are_ordered() -> None:
    levels = (0.6, 0.8, 0.85, 0.94, 0.97, 0.99, 0.999)
    asked = [
        ask(PredictivePolicy(SETTINGS, tape(60), QuantileDemand(q, 0)), 1, seen()).launch
        for q in levels
    ]
    assert asked == sorted(asked)
    assert asked[-1] > asked[-2]


def test_slow_boots_beyond_the_longest_horizon_scale_the_forecast() -> None:
    policy = point(tape(), safety=0)
    slow = seen(completed=(200_000_000,) * 100)
    decision = ask(policy, 1, slow)
    assert decision.launch == ceil(6 * 215.3 / 15)
    assert decision.reason == "forecast-extended"


# --- fallback ---------------------------------------------------------------------------------


def same_as_fallback(policy: Policy, reason: str, first_tick: int = 1) -> None:
    reference = fallback_policy(SETTINGS, PointDemand(1, buffer=0))
    arrivals = np.random.default_rng(3).poisson(6, 60)
    for tick in range(1, 60):
        now = seen(ready=int(arrivals[tick - 1]), arrivals=int(arrivals[tick]))
        expected, got = ask(reference, tick, now), ask(policy, tick, now)
        if tick >= first_tick:
            assert (got.launch, got.retire) == (expected.launch, expected.retire)
            assert got.reason == reason


def test_t73_a_missing_model_behaves_exactly_like_the_fallback() -> None:
    same_as_fallback(point(None), "fallback-missing")


def test_t73_a_profile_without_a_model_falls_back_alone() -> None:
    policy = point(replace(tape(), profiles={}))
    assert ask(policy, 1, seen(arrivals=4)).reason == "fallback-missing"


@pytest.mark.parametrize("bad", [np.nan, np.inf, -5.0])
@pytest.mark.parametrize("demand", [PointDemand(1, 0), QuantileDemand(0.9, 0)])
def test_t74_invalid_forecasts_are_never_used(
    bad: float, demand: PointDemand | QuantileDemand
) -> None:
    base = tape()
    broken = changed(
        base,
        mean=np.full_like(base.profiles["standard"].mean, bad),
        quantiles=np.full_like(base.profiles["standard"].quantiles, bad),
    )
    policy = PredictivePolicy(SETTINGS, broken, demand)
    reference = fallback_policy(SETTINGS, demand)
    for tick in range(1, 20):
        now = seen(arrivals=5)
        assert ask(policy, tick, now).reason == "fallback-invalid"
        assert ask(policy, tick, now).launch == ask(reference, tick, now).launch


def test_t74_a_forecast_that_ends_early_is_missing() -> None:
    policy = point(tape(ticks=5))
    assert ask(policy, 4, seen()).reason == "forecast"
    assert ask(policy, 5, seen()).reason == "fallback-missing"


def test_t72_stale_data_holds_the_last_forecast_and_then_falls_back() -> None:
    fresh = np.ones(100, dtype=np.bool_)
    fresh[10:60] = False
    policy = point(changed(tape(), fresh=fresh))
    reasons = [ask(policy, tick, seen(arrivals=6)).reason for tick in range(1, 70)]
    assert reasons[:9] == ["forecast"] * 9
    assert reasons[9:17] == ["forecast-held"] * 8  # Two minutes.
    assert reasons[17:59] == ["fallback-stale"] * 42
    assert reasons[59:] == ["forecast"] * 10


def test_t75_the_guard_hands_over_to_the_fallback_and_back() -> None:
    drifted = np.zeros(100, dtype=np.bool_)
    drifted[20:40] = True
    guarded = point(changed(tape(), drifted=drifted))
    free = point(changed(tape(), drifted=drifted), guard=False)
    reasons = [ask(guarded, tick, seen(arrivals=6)).reason for tick in range(1, 60)]
    assert reasons[19:39] == ["fallback-drift"] * 20
    assert set(reasons[:19] + reasons[39:]) == {"forecast"}
    assert {ask(free, tick, seen(arrivals=6)).reason for tick in range(1, 60)} == {"forecast"}
    assert guarded.reasons == {"forecast": 39, "fallback-drift": 20}


def test_t75_drift_hands_over_to_tracking_with_the_same_reserve() -> None:
    policy = point(changed(tape(), drifted=np.ones(100, dtype=np.bool_)), safety=1)
    tracking = TargetTrackingPolicy(SETTINGS, 300, 1, buffer=0)
    for tick, arrivals in enumerate((3, 9, 4, 6, 12, 5), start=1):
        now = seen(arrivals=arrivals)
        assert ask(policy, tick, now).launch == ask(tracking, tick, now).launch


def test_the_fallback_is_at_least_as_cautious_as_the_policy() -> None:
    now = seen(arrivals=6)
    for safety in (0.0, 1.0, 3.0):
        plain = TargetTrackingPolicy(SETTINGS, 300, safety, buffer=0)
        fallback = fallback_policy(SETTINGS, PointDemand(safety, 0))
        assert ask(fallback, 1, now).launch > ask(plain, 1, now).launch


def test_specs_build_predictive_policies() -> None:
    for values in (
        {"kind": "predictive_point", "model": "tree_poisson", "safety": 1},
        {"kind": "predictive_quantile", "model": "poisson_linear", "level": 0.9},
        {"kind": "true_rate", "safety": 1},
    ):
        spec = POLICY_SPEC.validate_python(values)
        assert ask(build_policy(spec, 15, None, tape()), 1, seen()).reason == "forecast"
        with pytest.raises(ValueError, match="forecast"):
            build_policy(spec, 15, None)
    with pytest.raises(ValueError, match="interval"):
        build_policy(spec, 30, None, tape())
