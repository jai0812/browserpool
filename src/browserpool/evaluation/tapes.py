"""Prepare the forecasts that a predictive policy will see during a replay.

Models are fitted only on days before the forecasts they make. With daily refits, each new day
starts with a model trained on the 28 days before it.
"""

import hashlib
import json
import os
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from browserpool.config import load_scenario, to_us
from browserpool.controller.forecast import ForecastTape, ProfileForecast
from browserpool.controller.specs import ForecastSpec, TrueRateSpec
from browserpool.evaluation.files import source_hash
from browserpool.evaluation.forecast_study import BIN_S, Series, load_series, mean_loss
from browserpool.evaluation.splits import load_yaml
from browserpool.evaluation.window import DAY_S
from browserpool.forecasting.calibration import Calibration
from browserpool.forecasting.features import (
    Bools,
    Floats,
    History,
    Table,
    build_features,
    build_target,
    origins_between,
)
from browserpool.forecasting.models import QUANTILES, Forecaster, make_model, to_counts
from browserpool.randomness import stream

TRUE_RATE = "true_rate"
HORIZONS = (1, 2, 4, 8)
PRIMARY = HORIZONS.index(2)
TRAIN_DAYS = 28
HOLD_DAYS = 7
FIT_SHARE = 0.5
PURGE_S = 180

GUARD_WINDOW = 2 * 3600 // BIN_S
GUARD_MINIMUM = 3600 // BIN_S
GUARD_TRIP = 1.05
GUARD_RECOVER = 1.0
_CODE = ("config", "schemas", "randomness", "traces", "forecasting", "evaluation/tapes")


@dataclass(frozen=True, slots=True)
class TapeRequest:
    scenario_path: Path
    seed: int
    days: tuple[float, float]
    model: str
    settings_path: Path | None
    refit: str = "daily"

    def describe(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "refit": self.refit,
            "settings": None if self.model == TRUE_RATE else self.settings(),
        }

    def settings(self) -> dict[str, Any]:
        """Settings by browser profile. `default` fills in whatever is not listed."""
        if self.settings_path is None:
            raise ValueError("policies that use a forecast need a forecast settings file")
        known = _settings(self.settings_path)
        usual = known["default"]["standard"]
        listed = known.get(self.scenario_path.stem, {})
        return {
            profile: {**usual, **listed.get(profile, {})}[self.model]
            for profile in ("standard", *listed)
        }

    def identity(self) -> str:
        content = {
            **self.describe(),
            "demand": _demand(self.scenario_path),
            "seed": self.seed,
            "days": self.days,
            "code": source_hash(_CODE),
        }
        digest = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()
        return f"{self.scenario_path.stem}-{self.seed}-{self.model}-{digest[:16]}"


@lru_cache(maxsize=256)
def _demand(path: Path) -> dict[str, Any]:
    """What a forecast depends on. Sessions, prices and machines are left out."""
    scenario = load_scenario(path)
    keep = {"start", "horizon_days", "arrivals", "profile_shares"}
    return {
        "trace": scenario.trace.model_dump(mode="json", include=keep),
        "telemetry": scenario.telemetry.model_dump(mode="json"),
    }


@lru_cache(maxsize=4)
def _settings(path: Path) -> dict[str, Any]:
    content: dict[str, Any] = load_yaml(path)
    return content


def request_for(
    spec: ForecastSpec, scenario: Path, seed: int, days: tuple[float, float], settings: Path | None
) -> TapeRequest:
    if isinstance(spec, TrueRateSpec):
        return TapeRequest(scenario, seed, days, TRUE_RATE, None, "never")
    return TapeRequest(scenario, seed, days, spec.model, settings, spec.refit)


def load_or_build(request: TapeRequest, cache: Path | None) -> ForecastTape:
    if cache is None:
        return build_tape(request)
    path = cache / f"{request.identity()}.npz"
    if not path.exists():
        tape = build_tape(request)
        cache.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(f".{os.getpid()}.partial")
        with partial.open("wb") as file:
            np.savez(
                file,
                allow_pickle=False,
                **{
                    f"{name}/{field}": getattr(forecast, field)
                    for name, forecast in tape.profiles.items()
                    for field in ProfileForecast.__slots__
                },
            )
        os.replace(partial, path)
    return _load(path)


@lru_cache(maxsize=3)
def _load(path: Path) -> ForecastTape:
    with np.load(path, allow_pickle=False) as saved:
        names = sorted({key.split("/")[0] for key in saved.files})
        return _tape(
            {
                name: ProfileForecast(
                    **{field: saved[f"{name}/{field}"] for field in ProfileForecast.__slots__}
                )
                for name in names
            }
        )


def _tape(profiles: dict[str, ProfileForecast]) -> ForecastTape:
    return ForecastTape(
        interval_us=to_us(BIN_S),
        horizons_us=tuple(to_us(h * BIN_S) for h in HORIZONS),
        levels=QUANTILES,
        profiles=profiles,
    )


def build_tape(request: TapeRequest) -> ForecastTape:
    series = load_series(request.scenario_path, request.seed, request.days[1])
    return _tape({name: _profile(request, name, one) for name, one in series.items()})


def _profile(request: TapeRequest, name: str, series: Series) -> ProfileForecast:
    history = series.history
    first = round(request.days[0] * DAY_S) // BIN_S
    rows = np.arange(first, len(history.counts) + 1)
    tables = [build_features(history, h) for h in HORIZONS]
    fresh = tables[0].columns["staleness"][rows] <= history.lag_bins
    mean = np.full((len(rows), len(HORIZONS)), np.nan)
    quantiles = np.full((len(rows), len(HORIZONS), len(QUANTILES)), np.nan)

    if request.model == TRUE_RATE:
        # The hidden rate is known for every bin of the trace, so nothing is ever stale.
        truth = np.concatenate([[0.0], np.cumsum(series.truth)])
        for i, h in enumerate(HORIZONS):
            mean[:, i] = truth[np.minimum(rows + h, len(truth) - 1)] - truth[rows]
        # Gaps still hide counts from every policy; keep the flag for comparison.
        return ProfileForecast(mean, quantiles, fresh, np.zeros(len(rows), dtype=np.bool_))

    options = request.settings()
    settings = options.get(name, options["standard"])
    noise = stream(request.seed, "forecast", "noise").random(len(history.counts) + 1)
    kept = stream(request.seed, "forecast", "rows").random(len(noise)) < FIT_SHARE
    reference = np.full((len(rows), len(QUANTILES)), np.nan)

    days = rows * BIN_S / DAY_S
    refit = np.minimum(np.floor(days - request.days[0]), np.ceil(np.ptp(request.days)) - 1)
    if request.refit == "never":
        refit = np.zeros(len(rows))
    for step in np.unique(refit):
        now = refit == step
        cutoff = request.days[0] + float(step)
        for i, table in enumerate(tables):
            counts, known = build_target(history, table.horizon)
            trainer = _Trainer(training_spans(history, known & kept, cutoff), table, counts, noise)
            part = table.take(rows[now])
            model, shift = trainer.fit(request.model, settings)
            predicted = model.predict(part)
            quantiles[now, i] = shift.apply(predicted) if shift else predicted
            expected = model.mean(part)
            if expected is not None:
                mean[now, i] = expected
            if i == PRIMARY:
                moving, _ = trainer.fit("ewma", {"half_life_s": 300})
                reference[now] = moving.predict(part)

    counts, known = build_target(history, HORIZONS[PRIMARY])
    actual, resolved = counts[rows], known[rows]
    drifted = trailing_guard(
        np.where(resolved, mean_loss(actual, to_counts(quantiles[:, PRIMARY])), 0),
        np.where(resolved, mean_loss(actual, to_counts(reference)), 0),
        delay=HORIZONS[PRIMARY] + history.lag_bins,
    )
    return ProfileForecast(mean, quantiles, fresh, drifted)


def training_spans(history: History, usable: Bools, cutoff: float) -> tuple[Bools, Bools, Bools]:
    """Split the 28 days before `cutoff` into three spans of 14, 7 and 7 days, or less."""
    begin = max(cutoff - TRAIN_DAYS, 0)
    middle, late = cutoff - 2 * HOLD_DAYS, cutoff - HOLD_DAYS
    if middle <= begin:
        raise ValueError(f"forecasts need more than {2 * HOLD_DAYS} days of history")
    edges = (begin, middle, late, cutoff)
    first, second, third = (
        origins_between(history, a, b, PURGE_S) & usable for a, b in pairwise(edges)
    )
    return first, second, third


@dataclass(frozen=True, slots=True)
class _Trainer:
    spans: tuple[Bools, Bools, Bools]
    table: Table
    counts: Floats
    noise: Floats

    def fit(self, kind: str, settings: dict[str, Any]) -> tuple[Forecaster, Calibration | None]:
        first, second, third = self.spans
        # Models of the mean already measure their spread on the last week, before refitting.
        shift = None
        if kind == "tree_quantile":
            trial = make_model(kind, settings).fit(
                self.table, self.counts, self.noise, first, second
            )
            shift = Calibration.fit(
                trial.predict(self.table.take(third)), (self.counts + self.noise)[third]
            )
        model = make_model(kind, settings).fit(
            self.table, self.counts, self.noise, first | second, third
        )
        return model, shift


def trailing_guard(model: Floats, reference: Floats, delay: int) -> Bools:
    """Flag ticks at which the model has recently done worse than the reference.

    Losses at origin `j` count from tick `j + delay`, when their outcome has been published.
    """
    size = len(model)
    ends = np.maximum(np.arange(size) - delay + 1, 0)
    starts = np.maximum(ends - GUARD_WINDOW, 0)
    sums = [np.concatenate([[0.0], np.cumsum(x)]) for x in (model, reference)]
    recent, usual = (total[ends] - total[starts] for total in sums)
    flags = np.zeros(size, dtype=np.bool_)
    active = False
    for tick in range(size):
        if ends[tick] - starts[tick] >= GUARD_MINIMUM:
            limit = GUARD_RECOVER if active else GUARD_TRIP
            active = bool(recent[tick] > limit * usual[tick])
        flags[tick] = active
    return flags
