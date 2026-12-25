"""T47-T63: features, models, calibration and scores."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from browserpool.config import load_scenario
from browserpool.forecasting import scores
from browserpool.forecasting.calibration import Calibration
from browserpool.forecasting.features import (
    FEATURE_NAMES,
    Floats,
    History,
    build_features,
    build_target,
    origins_between,
)
from browserpool.forecasting.models import (
    MODELS,
    QUANTILES,
    Forecaster,
    IncompatibleModelError,
    load_model,
    make_model,
    to_counts,
)
from browserpool.traces.generate import expected_arrivals, generate
from browserpool.traces.observe import bin_arrivals

ROOT = Path(__file__).parents[2]
DAY = 5760
START = datetime(2026, 2, 2, tzinfo=UTC)
SETTINGS: dict[str, dict[str, object]] = {
    "constant": {},
    "persistence": {},
    "seasonal_naive": {"from": "day_ago"},
    "ewma": {"half_life_s": 300},
    "poisson_linear": {"alpha": 0.001},
    "tree_poisson": {"num_leaves": 7, "min_data_in_leaf": 100, "relative": True},
    "tree_quantile": {"num_leaves": 7, "min_data_in_leaf": 100, "relative": False},
}


def history(
    counts: object, *, lag: int = 0, timezone: str = "UTC", start: datetime = START
) -> History:
    values = np.asarray(counts, dtype=np.int64)
    return History(start, timezone, 15, values, np.ones(len(values), dtype=np.bool_), lag)


def seasonal(days: float = 9, seed: int = 0, level: float = 4) -> History:
    clock = np.arange(int(days * DAY)) / DAY
    rng = np.random.default_rng(seed)
    return history(rng.poisson(level * (1 + 0.8 * np.sin(2 * np.pi * clock))))


# --- features ---------------------------------------------------------------------------------


def test_t47_lags_and_windows_by_hand() -> None:
    columns = build_features(history([5, 0, 3, 8, 1]), 1).columns
    assert columns["lag_1"][1:].tolist() == [5, 0, 3, 8, 1]
    assert np.isnan(columns["lag_1"][0])
    assert columns["lag_2"][2:].tolist() == [5, 0, 3, 8]
    assert columns["mean_1m"][5] == 3  # The last four bins: 0, 3, 8, 1.
    assert columns["max_5m"][1:].tolist() == [5, 5, 5, 8, 8]
    assert columns["std_5m"][2] == 2.5


def test_t47_ewma_equals_the_target_tracking_estimate() -> None:
    counts = [10, 0, 4]
    keep = 0.5 ** (15 / 60)
    top = 10 * keep**2 + 0 * keep + 4
    expected = top / (keep**2 + keep + 1)
    assert build_features(history(counts), 1).columns["ewma_60"][3] == pytest.approx(expected)


@pytest.mark.parametrize("lag", [0, 2])
@pytest.mark.parametrize("timezone", ["UTC", "America/New_York"])
def test_t48_the_future_cannot_change_a_feature(lag: int, timezone: str) -> None:
    # Spans the March 2026 daylight-saving change in New York.
    past = replace(
        seasonal(10), lag_bins=lag, timezone=timezone, start=datetime(2026, 3, 1, tzinfo=UTC)
    )
    past.observed[7 * DAY + 100 : 7 * DAY + 140] = False
    full = build_features(past, 8)
    rng = np.random.default_rng(1)
    for origin in [0, 1, 33, DAY, 7 * DAY + 120, 7 * DAY + 145, 8 * DAY + 7, 10 * DAY]:
        published = max(origin - lag, 0)
        changed = past.counts.copy()
        changed[published:] = rng.integers(1000, 2000, len(changed) - published)
        hidden = past.observed.copy()
        hidden[published:] = rng.random(len(changed) - published) < 0.5
        altered = build_features(replace(past, counts=changed, observed=hidden), 8)
        for name, column in full.columns.items():
            np.testing.assert_array_equal(column[origin], altered.columns[name][origin], name)


def test_t48_the_leak_check_would_notice_a_leak() -> None:
    past = seasonal(2)
    changed = past.counts.copy()
    changed[DAY:] += 1000
    altered = replace(past, counts=changed)
    # A one-bin misalignment, the commonest leak, reads the bin that starts at the origin.
    for name in ("lag_1", "mean_1m", "max_60m", "ewma_3600", "last_seen"):
        before, after = (build_features(h, 1).columns[name] for h in (past, altered))
        assert before[DAY] == after[DAY]
        assert before[DAY + 1] != after[DAY + 1]
    with pytest.raises(ValueError, match="before they happen"):
        replace(past, lag_bins=-1)


def test_online_features_equal_batch_features() -> None:
    past = replace(seasonal(9), lag_bins=2)
    batch = build_features(past, 2)
    for origin in (5, 3000, 8 * DAY + 11):
        so_far = replace(past, counts=past.counts[:origin], observed=past.observed[:origin])
        live = build_features(so_far, 2)
        for name, column in batch.columns.items():
            np.testing.assert_array_equal(live.columns[name][-1], column[origin], name)


def test_t49_targets_are_half_open_and_stop_at_the_end() -> None:
    target, known = build_target(history([1, 2, 4, 8]), 2)
    assert target[:3].tolist() == [3, 6, 12]
    assert known.tolist() == [True, True, True, False, False]


def test_t49_targets_near_a_boundary_are_dropped() -> None:
    past = seasonal(3)
    train = origins_between(past, 0, 2, purge_s=180)
    later = origins_between(past, 2, 3, purge_s=180)
    assert not (train & later).any()
    last = np.flatnonzero(train)[-1]
    # The longest horizon (8 bins) plus the longest delay (2 bins) ends before day 2.
    assert last + 8 + 2 <= 2 * DAY
    assert np.flatnonzero(later)[0] == 2 * DAY


def test_t54_missing_counts_are_not_zero_demand() -> None:
    past = history([6] * 40)
    past.observed[30:40] = False
    past.counts[30:40] = 0
    columns = build_features(past, 1).columns
    assert np.isnan(columns["lag_1"][40])
    assert columns["mean_5m"][40] == 6
    assert columns["ewma_60"][40] == pytest.approx(6)
    assert columns["last_seen"][40] == 6
    assert columns["missing_5m"][40] == 0.5
    assert columns["staleness"][40] == 10
    _, known = build_target(past, 2)
    assert known[28]
    assert not known[29]


def test_seasonal_features_follow_local_time_across_daylight_saving() -> None:
    # New York clocks go forward on Sunday 8 March 2026. A job runs at 09:00 local time.
    start = datetime(2026, 3, 1, 5, tzinfo=UTC)  # Local midnight
    counts = np.zeros(10 * DAY, dtype=np.int64)
    nine = [day * DAY + 9 * 240 - (240 if day >= 7 else 0) for day in range(10)]
    counts[nine] = 50
    columns = build_features(history(counts, timezone="America/New_York", start=start), 1).columns
    assert columns["day_ago"][nine[7]] == 50  # The Sunday that changes
    assert columns["day_ago"][nine[8]] == 50
    assert columns["week_ago"][nine[9]] == 50
    assert columns["season"][nine[9]] == 50


def test_season_uses_only_days_of_the_same_kind() -> None:
    counts = np.zeros(14 * DAY, dtype=np.int64)  # Monday to the second Sunday
    for day in range(14):
        counts[day * DAY + 100] = 1 if day % 7 >= 5 else 9
    season = build_features(history(counts), 1).columns["season"]
    assert season[7 * DAY + 100] == 9
    assert season[12 * DAY + 100] == 1


# --- models -----------------------------------------------------------------------------------


def train(kind: str, past: History, horizon: int = 2) -> tuple[Forecaster, Floats, Floats]:
    """Fit on days 0-7 and return the model, predictions and smoothed actuals after day 8."""
    table = build_features(past, horizon)
    counts, known = build_target(past, horizon)
    noise = np.random.default_rng(5).random(len(counts))
    fit = origins_between(past, 0, 6, 180) & known
    hold = origins_between(past, 6, 8, 180) & known
    late = origins_between(past, 8, 9, 180) & known
    model = make_model(kind, SETTINGS[kind]).fit(table, counts, noise, fit, hold)
    return model, model.predict(table.take(late)), (counts + noise)[late]


@pytest.mark.parametrize("kind", MODELS)
def test_t55_t56_t57_forecasts_are_valid_and_survive_saving(kind: str, tmp_path: Path) -> None:
    past = seasonal()
    past.observed[8 * DAY + 50 : 8 * DAY + 90] = False
    model, forecast, _ = train(kind, past)
    assert np.isfinite(forecast).all()
    assert (np.diff(forecast, axis=1) >= 0).all()
    assert (to_counts(forecast) >= 0).all()
    model.save(tmp_path / "model.json", training_end_day=8)
    loaded = load_model(tmp_path / "model.json")
    table = build_features(past, 2)
    np.testing.assert_allclose(loaded.predict(table), model.predict(table), rtol=1e-12)
    with pytest.raises(ValueError, match="2 bins, not 4"):
        loaded.predict(build_features(past, 4))


@pytest.mark.parametrize("kind", MODELS)
def test_t54_a_quiet_customer_gets_a_forecast_of_nothing(kind: str) -> None:
    _, forecast, _ = train(kind, history(np.zeros(9 * DAY, dtype=np.int64)))
    assert to_counts(forecast).max() == 0


@pytest.mark.parametrize("kind", ["poisson_linear", "tree_poisson"])
def test_a_quiet_model_survives_saving(kind: str, tmp_path: Path) -> None:
    past = history(np.zeros(9 * DAY, dtype=np.int64))
    model, _, _ = train(kind, past)
    model.save(tmp_path / "model.json")
    table = build_features(past, 2)
    np.testing.assert_array_equal(
        load_model(tmp_path / "model.json").predict(table), model.predict(table)
    )


def test_t57_a_model_with_other_features_is_rejected(tmp_path: Path) -> None:
    model, _, _ = train("ewma", seasonal())
    path = tmp_path / "model.json"
    model.save(path)
    path.write_text(path.read_text().replace('"lag_1"', '"lag_one"'))
    with pytest.raises(IncompatibleModelError, match="features"):
        load_model(path)


@pytest.mark.parametrize("kind", ["poisson_linear", "tree_poisson", "tree_quantile"])
def test_t50_training_ignores_everything_after_its_cutoff(kind: str) -> None:
    past = seasonal()
    counts = past.counts.copy()
    counts[8 * DAY :] = 500
    first, _, _ = train(kind, past)
    second, _, _ = train(kind, replace(past, counts=counts))
    early = build_features(past, 2).take(origins_between(past, 0, 8, 180))
    np.testing.assert_array_equal(first.predict(early), second.predict(early))


@pytest.mark.parametrize("kind", ["poisson_linear", "tree_poisson", "tree_quantile"])
def test_learning_models_beat_a_constant_only_when_there_is_a_pattern(kind: str) -> None:
    def loss(name: str, past: History) -> float:
        _, forecast, actual = train(name, past)
        columns = [scores.pinball(actual, forecast[:, i], q) for i, q in enumerate(QUANTILES)]
        return float(np.mean(columns))

    assert loss(kind, seasonal()) < 0.8 * loss("constant", seasonal())
    shuffled = seasonal()
    np.random.default_rng(9).shuffle(shuffled.counts)
    # With the pattern destroyed there is nothing to learn; success would mean a leak.
    assert loss(kind, shuffled) > 0.98 * loss("constant", shuffled)


def test_relative_trees_follow_demand_beyond_the_training_range() -> None:
    past = seasonal()
    past.counts[8 * DAY :] *= 4
    table = build_features(past, 2)
    late = table.take(origins_between(past, 8.1, 9, 180))
    counts, known = build_target(past, 2)
    noise = np.zeros(len(counts))
    fit, hold = (origins_between(past, a, b, 180) & known for a, b in ((0, 6), (6, 8)))
    medians = {}
    for relative in (False, True):
        settings = {**SETTINGS["tree_quantile"], "relative": relative}
        model = make_model("tree_quantile", settings).fit(table, counts, noise, fit, hold)
        medians[relative] = np.max(model.predict(late)[:, 0])
    assert medians[False] < counts[fit | hold].max()
    assert medians[True] > 1.5 * medians[False]


# --- calibration and scores -------------------------------------------------------------------


def test_smoothing_recovers_exact_count_quantiles() -> None:
    counts = np.random.default_rng(2).poisson(1.3, 200_000)
    smoothed = counts + np.random.default_rng(3).random(len(counts))
    estimate = to_counts(np.quantile(smoothed, QUANTILES))
    assert estimate.tolist() == np.quantile(counts, QUANTILES, method="inverted_cdf").tolist()


def test_t59_t62_calibration_fixes_a_known_error_on_new_data() -> None:
    rng = np.random.default_rng(4)
    level = rng.uniform(5, 50, 40_000)
    actual = level + np.sqrt(level + 1) * rng.normal(size=len(level))
    too_low = np.repeat((level - np.sqrt(level + 1))[:, None], len(QUANTILES), axis=1)
    first, second = slice(0, 20_000), slice(20_000, None)
    fixed = Calibration.fit(too_low[first], actual[first]).apply(too_low[second])
    for index, target in enumerate(QUANTILES):
        assert np.mean(actual[second] <= too_low[second, index]) < 0.2
        assert np.mean(actual[second] <= fixed[:, index]) == pytest.approx(target, abs=0.01)


def test_t60_crossing_quantiles_are_sorted() -> None:
    crossed = np.array([[5.0, 4.0, 6.0, 7.0, 6.5]])
    fixed = Calibration((0.0,) * 5).apply(crossed)
    assert fixed.tolist() == [[4.0, 5.0, 6.0, 6.5, 7.0]]


def test_t63_a_demand_shift_shows_up_as_lost_coverage() -> None:
    past = seasonal()
    past.counts[8 * DAY :] *= 3
    _, forecast, actual = train("constant", past)
    assert np.mean(actual <= forecast[:, 3]) < 0.8


def test_scores_by_hand() -> None:
    actual, forecast = np.array([4.0, 0.0]), np.array([2.0, 1.0])
    assert scores.pinball(actual, forecast, 0.9).tolist() == pytest.approx([1.8, 0.1])
    assert scores.mae(actual, forecast) == 1.5
    assert scores.bias(actual, forecast) == -0.5
    assert scores.wape(actual, forecast) == 0.75
    assert scores.mase(actual, forecast, 3.0) == 0.5
    assert scores.coverage(actual, forecast) == 0.5
    assert scores.wape(np.zeros(2), forecast) is None
    assert scores.mase(actual, forecast, 0.0) is None
    assert scores.mae(np.zeros(0), np.zeros(0)) is None


def test_skill_intervals_cover_a_known_effect() -> None:
    rng = np.random.default_rng(6)
    hits = 0
    for _ in range(300):
        base = rng.gamma(20, 5, 14)
        model = base * rng.normal(0.9, 0.05, 14)
        _, low, high = scores.skill_interval(model, base, rng, repeats=500)
        hits += low <= 0.1 <= high
    # With only 14 blocks this interval is known to be slightly too narrow.
    assert 0.86 <= hits / 300 <= 0.98


def test_the_true_rate_matches_generated_demand() -> None:
    for name in ("w03-scheduled-batches", "w06-clustered-bursts"):
        scenario = load_scenario(ROOT / "configs" / "scenarios" / f"{name}.yaml")
        trace = generate(scenario, 11)
        bins = bin_arrivals(trace.arrival_us, trace.horizon_us, 15_000_000, scenario.telemetry)
        mean = expected_arrivals(scenario, 11, 15)
        assert len(mean) == len(bins.counts)
        z = (bins.counts.sum() - mean.sum()) / np.sqrt(mean.sum())
        assert abs(z) < 4
        assert np.corrcoef(mean, bins.counts)[0, 1] > 0.5


def test_every_declared_feature_is_built_once() -> None:
    assert len(set(FEATURE_NAMES)) == len(FEATURE_NAMES)
    assert set(FEATURE_NAMES) <= set(build_features(seasonal(1), 2).columns)
