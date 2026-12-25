"""Forecasts prepared for a replay: no future data, daily refits and the drift guard."""

from pathlib import Path

import numpy as np
import pytest

from browserpool.controller.specs import POLICY_SPEC
from browserpool.evaluation import tapes
from browserpool.evaluation.forecast_study import BIN_S, Series, load_series
from browserpool.evaluation.runs import RunRequest, execute, save_run
from browserpool.evaluation.tapes import TapeRequest, build_tape, load_or_build, trailing_guard
from browserpool.forecasting.features import History

ROOT = Path(__file__).parents[2]
SETTINGS = ROOT / "configs" / "forecast-settings.yaml"
W02 = ROOT / "configs" / "scenarios" / "w02-seasonal.yaml"
W13 = ROOT / "configs" / "scenarios" / "w13-telemetry-defects.yaml"
DAY = 86_400 // BIN_S


def request(model: str = "poisson_linear", days: tuple[float, float] = (28, 30), **more: object):  # type: ignore[no-untyped-def]
    return TapeRequest(W02, 11, days, model, SETTINGS, **more)  # type: ignore[arg-type]


@pytest.mark.parametrize("model", ["poisson_linear", "seasonal_naive"])
def test_t47_future_demand_cannot_change_a_tape(
    model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Replace everything after an instant with noise; every earlier forecast must stay."""
    honest = build_tape(request(model)).profiles["standard"]
    cut = 28 * DAY + DAY + DAY // 2  # The middle of the second replayed day, after a refit.
    original = load_series

    def tampered(path: Path, seed: int, last_day: float) -> dict[str, Series]:
        result = {}
        for name, series in original(path, seed, last_day).items():
            h = series.history
            counts = h.counts.copy()
            counts[cut:] = np.random.default_rng(0).integers(0, 500, len(counts) - cut)
            changed = History(h.start, h.timezone, h.bin_s, counts, h.observed, h.lag_bins)
            result[name] = Series(changed, series.truth)
        return result

    monkeypatch.setattr(tapes, "load_series", tampered)
    other = build_tape(request(model)).profiles["standard"]
    last = cut - 28 * DAY
    for name in ("mean", "quantiles", "fresh", "drifted"):
        first, second = getattr(honest, name), getattr(other, name)
        assert np.array_equal(first[: last + 1], second[: last + 1], equal_nan=True)
    if model == "seasonal_naive":
        return  # It uses demand at least 22 hours old, so later forecasts match as well.
    assert not np.array_equal(honest.mean[last + 1 :], other.mean[last + 1 :])


def test_daily_refits_change_only_later_days() -> None:
    daily = build_tape(request()).profiles["standard"]
    once = build_tape(request(refit="never")).profiles["standard"]
    assert len(daily.mean) == 2 * DAY + 1
    assert np.array_equal(daily.mean[:DAY], once.mean[:DAY])
    assert not np.array_equal(daily.mean[DAY:], once.mean[DAY:])


def test_guard_trips_on_a_worse_model_and_recovers() -> None:
    size = 4000
    reference = np.ones(size)
    model = np.ones(size)
    model[1000:2000] = 1.5
    drifted = trailing_guard(model, reference, delay=3)
    assert not drifted[:1000].any()
    assert drifted[1200:2000].all()
    assert not drifted[-1000:].any()
    # A forecast is judged only once its outcome has been published.
    assert not drifted[1000 + 2]


def test_stale_ticks_match_the_telemetry_gap() -> None:
    tape = build_tape(TapeRequest(W13, 11, (0.3, 0.5), "true_rate", SETTINGS)).profiles["standard"]
    seconds = 0.3 * 86_400 + np.arange(len(tape.fresh)) * BIN_S
    # Counts arrive 30 seconds late, so staleness starts and ends that much later.
    inside = (seconds >= 32_400 + 45) & (seconds < 34_200 + 45)
    assert np.array_equal(~tape.fresh, inside)


def test_settings_come_from_the_scenario_then_the_default() -> None:
    w08 = ROOT / "configs" / "scenarios" / "w08-mixed-profiles.yaml"
    listed = TapeRequest(w08, 11, (28, 29), "poisson_linear", SETTINGS).settings()
    assert listed == {"standard": {"alpha": 0.1}, "heavy": {"alpha": 0.03}}
    assert TapeRequest(w08, 11, (28, 29), "constant", SETTINGS).settings()["heavy"] == {}
    unlisted = TapeRequest(Path("new.yaml"), 11, (28, 29), "poisson_linear", SETTINGS).settings()
    assert unlisted == {"standard": {"alpha": 0.01}}


def test_cached_tapes_are_identical(tmp_path: Path) -> None:
    asked = request("seasonal_naive", (28, 28.1))
    first = load_or_build(asked, tmp_path)
    second = load_or_build(asked, tmp_path)
    assert len(list(tmp_path.iterdir())) == 1
    assert first.checksum() == second.checksum()
    assert np.array_equal(first.profiles["standard"].mean, second.profiles["standard"].mean)


@pytest.mark.parametrize(
    "policy",
    [
        {"kind": "predictive_point", "model": "tree_poisson", "safety": 1},
        {"kind": "predictive_quantile", "model": "poisson_linear", "level": 0.9},
        {"kind": "true_rate", "safety": 1},
    ],
)
def test_t76_predictive_runs_repeat_exactly(tmp_path: Path, policy: dict[str, object]) -> None:
    asked = RunRequest(W02, 11, (28, 28.05), (0, 28), POLICY_SPEC.validate_python(policy), SETTINGS)
    runs = [execute(asked) for _ in range(2)]
    folders = [save_run(r, tmp_path / str(i)) for i, r in enumerate(runs)]
    for name in ("manifest.json", "summary.json", "decisions.json", "requests.parquet"):
        assert (folders[0] / name).read_bytes() == (folders[1] / name).read_bytes()
    assert runs[0].manifest["forecast"]["sha256"]
    assert sum(runs[0].decisions.values()) == 289  # Both ends of the window
