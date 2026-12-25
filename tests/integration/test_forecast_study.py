"""T51-T53, T58 and T61: the study keeps tuning, calibration, judging and test data apart."""

import json
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from typer.testing import CliRunner

from browserpool.cli import app
from browserpool.evaluation import forecast_study
from browserpool.evaluation.forecast_study import (
    ForecastStudy,
    Series,
    TuningRow,
    build_problem,
    judge,
    load_series,
    pick,
    run_study,
)
from browserpool.evaluation.splits import Splits, load_yaml
from browserpool.forecasting.calibration import Calibration

ROOT = Path(__file__).parents[2]
EXPERIMENTS = ROOT / "configs" / "experiments"
W02 = ROOT / "configs" / "scenarios" / "w02-seasonal.yaml"
SPLITS = Splits.model_validate(load_yaml(ROOT / "configs" / "splits.yaml"))
FULL = ForecastStudy.model_validate(load_yaml(EXPERIMENTS / "forecasts-development.yaml"))
SMOKE = ForecastStudy.model_validate(load_yaml(EXPERIMENTS / "forecasts-smoke.yaml"))
PER_DAY = 5760
CHOSEN = [
    TuningRow("w02-seasonal", "standard", "ewma", '{"half_life_s": 900}', 0, True),
    TuningRow("w02-seasonal", "standard", "poisson_linear", '{"alpha": 0.001}', 0, True),
]


@pytest.fixture(scope="module")
def series() -> Series:
    return load_series(W02, 17, SPLITS.calibration_days[1])["standard"]


def test_t53_held_out_days_are_not_even_loaded(series: Series) -> None:
    assert len(series.history.counts) == SPLITS.test_days[0] * PER_DAY
    assert len(series.truth) == SPLITS.test_days[0] * PER_DAY


@pytest.mark.parametrize("horizon_s", FULL.horizons_s)
def test_t49_t61_spans_never_share_or_touch_a_target(series: Series, horizon_s: int) -> None:
    p = build_problem(FULL, SPLITS, series.history, 17, horizon_s)
    spans = [np.flatnonzero(rows) for rows in (p.fit, p.hold, p.validation, p.judging)]
    for earlier, later in pairwise(spans):
        # Even with the longest publication delay, a target is known before the next span.
        assert earlier[-1] + (horizon_s + 30) / 15 <= later[0]
    assert spans[3][-1] < SPLITS.test_days[0] * PER_DAY


def test_t51_later_demand_changes_scores_but_not_the_fitted_model(
    series: Series, monkeypatch: pytest.MonkeyPatch
) -> None:
    changed = series.history.counts.copy()
    changed[39 * PER_DAY :] *= 2
    versions = [series, replace(series, history=replace(series.history, counts=changed))]
    seen: list[np.ndarray[tuple[int, ...], np.dtype[np.float64]]] = []
    scored = []
    original = Calibration.fit

    def spy(smoothed: np.ndarray[tuple[int, ...], np.dtype[np.float64]], actual: object) -> object:
        seen.append(smoothed)
        return original(smoothed, actual)  # type: ignore[arg-type]

    monkeypatch.setattr(Calibration, "fit", spy)
    for version in versions:
        monkeypatch.setattr(forecast_study, "load_series", lambda *_, v=version: {"standard": v})
        scored.append(judge(SMOKE, SPLITS, W02, 17, CHOSEN))
    half = len(seen) // 2
    for before, after in zip(seen[:half], seen[half:], strict=True):
        np.testing.assert_array_equal(before, after)
    assert scored[0][0].loss != scored[1][0].loss


def test_no_forecast_beats_the_true_rate_on_smooth_demand(series: Series) -> None:
    rows = judge(SMOKE, SPLITS, W02, 17, CHOSEN)
    losses = {r.model: r.loss for r in rows if not r.calibrated}
    assert losses["true_rate"] < min(losses["ewma"], losses["poisson_linear"])
    truth = next(r for r in rows if r.model == "true_rate")
    # The scoring and smoothing are right only if perfect knowledge gives perfect coverage.
    assert truth.cover_p50 == pytest.approx(0.5, abs=0.015)
    assert truth.cover_p95 == pytest.approx(0.95, abs=0.006)
    assert truth.cover_p99 == pytest.approx(0.99, abs=0.003)


def test_the_simplest_good_enough_model_is_picked() -> None:
    def rows(**losses: float) -> list[TuningRow]:
        return [TuningRow("s", "p", kind, "{}", loss, True) for kind, loss in losses.items()]

    others = {"constant": 9.0, "ewma": 1.005, "poisson_linear": 1.0, "tree_quantile": 0.999}
    assert pick(SMOKE, rows(**others)) == "ewma"
    assert pick(SMOKE, rows(**{**others, "tree_quantile": 0.9})) == "tree_quantile"


def test_t52_t58_misuse_is_refused(tmp_path: Path) -> None:
    values = load_yaml(EXPERIMENTS / "forecasts-smoke.yaml")
    values["splits"] = str(ROOT / "configs" / "splits.yaml")
    values["scenarios"] = [str(W02)]

    def attempt(**changes: object) -> None:
        path = tmp_path / "study.yaml"
        path.write_text(json.dumps({**values, **changes}))
        run_study(path, tmp_path / "out", 1)

    with pytest.raises(ValueError, match="held out"):
        attempt(judging_seeds=[101])
    with pytest.raises(ValueError, match="different seeds"):
        attempt(judging_seeds=[11])
    with pytest.raises(ValueError, match="baseline"):
        attempt(baseline="magic")
    with pytest.raises(ValueError, match="candidates"):
        attempt(max_candidates=1)
    assert not (tmp_path / "out").exists()
    long = SMOKE.model_copy(update={"horizons_s": (240,)})
    history = load_series(W02, 17, 1)["standard"].history
    with pytest.raises(ValueError, match="purge"):
        build_problem(long, SPLITS, history, 17, 240)


def test_the_study_is_repeatable(tmp_path: Path) -> None:
    config = str(EXPERIMENTS / "forecasts-smoke.yaml")
    folders = []
    for workers in ("1", "2"):
        output = tmp_path / workers
        arguments = ["--config", config, "--workers", workers, "--output", str(output)]
        result = CliRunner().invoke(app, ["forecast-study", *arguments])
        assert result.exit_code == 0, result.output
        folders.append(next(output.iterdir()))
    for name in ("tuning.csv", "scores.csv", "report.md", "manifest.json"):
        assert (folders[0] / name).read_bytes() == (folders[1] / name).read_bytes()
