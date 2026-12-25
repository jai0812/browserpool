"""Tune forecast models on one seed, then judge them on other seeds and later days.

Order of events for each scenario and browser profile:
1. Settings are chosen on the tuning seed: fit on training days, score on validation days.
2. On each judging seed, models are fitted on training days with those settings.
3. Calibration shifts are learned on that seed's validation days.
4. All models are scored on the days after that.

Every trace is cut before the held-out test days, so no code here can read them.
"""

import csv
import hashlib
import json
import multiprocessing as mp
import os
import platform
import time
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, fields
from itertools import product
from pathlib import Path
from typing import Annotated, Any

import numpy as np
from pydantic import Field
from scipy.stats import poisson

from browserpool.config import Config, load_scenario, to_us
from browserpool.evaluation.files import source_hash, write_json
from browserpool.evaluation.splits import Days, Splits, load_yaml
from browserpool.evaluation.window import DAY_S, cut_telemetry, cut_trace
from browserpool.forecasting import scores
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
from browserpool.forecasting.models import QUANTILES, make_model, to_counts
from browserpool.randomness import stream
from browserpool.traces.generate import expected_arrivals, generate
from browserpool.traces.observe import bin_arrivals

BIN_S = 15
ORACLE = "true_rate"


class ForecastStudy(Config):
    study_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]*$")]
    splits: str
    scenarios: Annotated[tuple[str, ...], Field(min_length=1)]
    tuning_seed: int
    judging_seeds: Annotated[tuple[int, ...], Field(min_length=1)]
    horizons_s: tuple[int, ...] = (15, 30, 60, 120)
    primary_horizon_s: int = 30
    """Closest to the lead time of a slow boot (about 23 seconds)."""
    baseline: str = "ewma"
    simpler_within: Annotated[float, Field(ge=0)] = 0.01
    """Prefer a simpler model whose tuning loss is within this share of the best."""
    hold_from_day: float = 21
    fit_share: Annotated[float, Field(gt=0, le=1)] = 0.5
    """Random share of training origins used. Neighbouring origins are nearly identical."""
    max_candidates: Annotated[int, Field(gt=0)] = 8
    models: Annotated[tuple[dict[str, Any], ...], Field(min_length=1)]
    """From simplest to most complex."""

    def candidates(self) -> dict[str, list[dict[str, Any]]]:
        expanded = {}
        for grid in self.models:
            keys = [k for k in grid if k != "kind"]
            values = [grid[k] if isinstance(grid[k], list) else [grid[k]] for k in keys]
            options = [dict(zip(keys, v, strict=True)) for v in product(*values)]
            if len(options) > self.max_candidates:
                raise ValueError(f"{grid['kind']} has {len(options)} candidates")
            for option in options:
                make_model(grid["kind"], option)
            expanded[str(grid["kind"])] = options
        if self.baseline not in expanded or self.primary_horizon_s not in self.horizons_s:
            raise ValueError("the baseline and primary horizon must be part of the study")
        return expanded


@dataclass(frozen=True, slots=True)
class TuningRow:
    scenario: str
    profile: str
    model: str
    settings: str
    loss: float
    chosen: bool


@dataclass(frozen=True, slots=True)
class ScoreRow:
    """Scores for one seed, horizon and model over the judging days."""

    scenario: str
    profile: str
    seed: int
    horizon_s: int
    model: str
    calibrated: bool
    settings: str
    origins: int
    loss: float
    """Pinball loss, averaged over the quantiles."""
    loss_p95: float
    mae: float | None
    wape: float | None
    mase: float | None
    rmse: float | None
    bias: float | None
    cover_p50: float | None
    cover_p80: float | None
    cover_p90: float | None
    cover_p95: float | None
    cover_p99: float | None
    busy_cover_p95: float | None
    """Coverage in the tenth of moments with the highest recent demand."""
    spread_p95_p50: float | None
    crossing: float | None
    fit_seconds: float
    daily_loss: str
    """Total loss per day, as JSON, for resampling whole days."""


@dataclass(frozen=True, slots=True)
class Series:
    """One customer profile under one seed, up to the end of the calibration days."""

    history: History
    truth: Floats
    """True mean arrivals per bin, for the unattainable bound only."""


@dataclass(frozen=True, slots=True)
class Problem:
    table: Table
    counts: Floats
    noise: Floats
    known: Bools
    fit: Bools
    hold: Bools
    validation: Bools
    judging: Bools


def load_series(path: Path, seed: int, last_day: float) -> dict[str, Series]:
    scenario = load_scenario(path)
    trace = cut_trace(generate(scenario, seed), 0, last_day)
    telemetry = cut_telemetry(scenario.telemetry, 0, last_day)
    truth = expected_arrivals(scenario, seed, BIN_S)[: round(last_day * DAY_S) // BIN_S]
    weights = scenario.trace.profile_shares
    result = {}
    for code, name in enumerate(trace.profiles):
        bins = bin_arrivals(
            trace.arrival_us[trace.profile == code], trace.horizon_us, to_us(BIN_S), telemetry
        )
        result[name] = Series(
            History(
                start=trace.start,
                timezone=scenario.trace.arrivals.timezone,
                bin_s=BIN_S,
                counts=bins.counts,
                observed=bins.observed,
                lag_bins=int(np.ceil(telemetry.delay_s / BIN_S)),
            ),
            truth * weights[name] / sum(weights.values()),
        )
    return result


def build_problem(
    study: ForecastStudy, splits: Splits, history: History, seed: int, horizon_s: int
) -> Problem:
    if horizon_s + history.lag_bins * BIN_S > splits.purge_s:
        raise ValueError("the purge must cover the horizon and the publication delay")
    horizon = horizon_s // BIN_S
    counts, known = build_target(history, horizon)
    noise = stream(seed, "forecast", "noise").random(len(counts))
    kept = stream(seed, "forecast", "rows").random(len(counts)) < study.fit_share

    def span(first: float, last: float) -> Bools:
        return origins_between(history, first, last, splits.purge_s) & known

    first, last = splits.train_days
    return Problem(
        table=build_features(history, horizon),
        counts=counts,
        noise=noise,
        known=known,
        fit=span(first, study.hold_from_day) & kept,
        hold=span(study.hold_from_day, last) & kept,
        validation=span(*splits.validation_days),
        judging=span(*splits.calibration_days),
    )


def mean_loss(counts: Floats, forecast: Floats) -> Floats:
    """Pinball loss per origin, averaged over the quantiles."""
    losses = [scores.pinball(counts, forecast[:, i], q) for i, q in enumerate(QUANTILES)]
    average: Floats = np.mean(losses, axis=0)
    return average


def tune(study: ForecastStudy, splits: Splits, path: Path) -> list[TuningRow]:
    rows = []
    last_day = splits.validation_days[1]
    for profile, series in load_series(path, study.tuning_seed, last_day).items():
        p = build_problem(study, splits, series.history, study.tuning_seed, study.primary_horizon_s)
        table, actual = p.table.take(p.validation), p.counts[p.validation]
        for kind, options in study.candidates().items():
            losses = []
            for settings in options:
                model = make_model(kind, settings)
                model.fit(p.table, p.counts, p.noise, p.fit, p.hold)
                losses.append(float(mean_loss(actual, to_counts(model.predict(table))).mean()))
            best = int(np.argmin(losses))
            rows += [
                TuningRow(path.stem, profile, kind, json.dumps(s, sort_keys=True), loss, i == best)
                for i, (s, loss) in enumerate(zip(options, losses, strict=True))
            ]
    return rows


def pick(study: ForecastStudy, rows: Iterable[TuningRow]) -> str:
    """Return the simplest model whose tuning loss is close to the best."""
    chosen = {row.model: row.loss for row in rows if row.chosen}
    limit = min(chosen.values()) * (1 + study.simpler_within)
    return next(kind for kind in study.candidates() if chosen[kind] <= limit)


def judge(
    study: ForecastStudy, splits: Splits, path: Path, seed: int, chosen: Sequence[TuningRow]
) -> list[ScoreRow]:
    rows = []
    for profile, series in load_series(path, seed, splits.calibration_days[1]).items():
        for horizon_s in study.horizons_s:
            p = build_problem(study, splits, series.history, seed, horizon_s)
            actual, smooth = p.counts[p.judging], (p.counts + p.noise)[p.judging]
            recent = p.table.columns["mean_5m"][p.judging]
            busy = recent >= np.nanquantile(recent, 0.9)
            days = (np.flatnonzero(p.judging) * BIN_S) // DAY_S
            past = p.table.columns["day_ago"] * p.table.horizon
            usable = (p.fit | p.hold) & ~np.isnan(past)
            naive = scores.mae(p.counts[usable], past[usable])

            def score(
                kind: str,
                settings: str,
                calibrated: bool,
                smoothed: Floats,
                mean: Floats | None,
                crossing: float | None,
                seconds: float,
                profile: str = profile,
                horizon_s: int = horizon_s,
                actual: Floats = actual,
                smooth: Floats = smooth,
                busy: Bools = busy,
                days: Any = days,
                naive: float | None = naive,
            ) -> None:
                counts = to_counts(smoothed)
                loss = mean_loss(actual, counts)
                daily = {int(d): float(loss[days == d].sum()) for d in np.unique(days)}
                cover = [scores.coverage(smooth, smoothed[:, i]) for i in range(len(QUANTILES))]
                rows.append(
                    ScoreRow(
                        scenario=path.stem,
                        profile=profile,
                        seed=seed,
                        horizon_s=horizon_s,
                        model=kind,
                        calibrated=calibrated,
                        settings=settings,
                        origins=len(actual),
                        loss=float(loss.mean()),
                        loss_p95=float(scores.pinball(actual, counts[:, 3], 0.95).mean()),
                        mae=scores.mae(actual, counts[:, 0]),
                        wape=scores.wape(actual, counts[:, 0]),
                        mase=scores.mase(actual, counts[:, 0], naive),
                        rmse=None if mean is None else scores.rmse(actual, mean),
                        bias=None if mean is None else scores.bias(actual, mean),
                        cover_p50=cover[0],
                        cover_p80=cover[1],
                        cover_p90=cover[2],
                        cover_p95=cover[3],
                        cover_p99=cover[4],
                        busy_cover_p95=scores.coverage(smooth[busy], smoothed[busy, 3]),
                        spread_p95_p50=float(np.mean(smoothed[:, 3] - smoothed[:, 0])),
                        crossing=crossing,
                        fit_seconds=seconds,
                        daily_loss=json.dumps(daily),
                    )
                )

            validation, judging = p.table.take(p.validation), p.table.take(p.judging)
            for tuned in chosen:
                if tuned.profile != profile:
                    continue
                begin = time.perf_counter()
                model = make_model(tuned.model, json.loads(tuned.settings))
                model.fit(p.table, p.counts, p.noise, p.fit, p.hold)
                seconds = time.perf_counter() - begin
                shift = Calibration.fit(
                    model.predict(validation), (p.counts + p.noise)[p.validation]
                )
                raw = model.raw(judging)
                crossing = float(np.mean((np.diff(raw, axis=1) < 0).any(axis=1)))
                plain, mean = np.sort(raw, axis=1), model.mean(judging)
                score(tuned.model, tuned.settings, False, plain, mean, crossing, seconds)
                score(tuned.model, tuned.settings, True, shift.apply(plain), mean, None, seconds)

            truth = np.concatenate([[0.0], np.cumsum(series.truth)])
            origins = np.flatnonzero(p.judging)
            mean = truth[origins + p.table.horizon] - truth[origins]
            ideal = np.column_stack([_smooth_poisson(mean, q) for q in QUANTILES])
            score(ORACLE, "{}", False, ideal, mean, None, 0.0)
    return rows


def _smooth_poisson(mean: Floats, level: float) -> Floats:
    """Quantile of a Poisson count plus uniform noise."""
    count = np.maximum(poisson.ppf(level, mean), 0)
    below, mass = poisson.cdf(count - 1, mean), poisson.pmf(count, mean)
    result: Floats = count + np.clip((level - below) / mass, 1e-9, 1)
    return result


def _tune_job(job: tuple[ForecastStudy, Splits, Path]) -> list[TuningRow]:
    return tune(*job)


def _judge_job(
    job: tuple[ForecastStudy, Splits, Path, int, list[TuningRow]],
) -> list[ScoreRow]:
    return judge(*job)


def run_study(path: Path, output: Path, workers: int) -> Path:
    study = ForecastStudy.model_validate(load_yaml(path))
    splits = Splits.model_validate(load_yaml(path.parent / study.splits))
    days: Days = (0, splits.calibration_days[1])
    splits.refuse_held_out([study.tuning_seed, *study.judging_seeds], days)
    if study.tuning_seed in study.judging_seeds:
        raise ValueError("tuning and judging must use different seeds")
    study.candidates()
    paths = [(path.parent / name).resolve() for name in study.scenarios]

    with mp.get_context("spawn").Pool(workers) as processes:
        tuning = [
            row
            for rows in processes.imap(_tune_job, [(study, splits, p) for p in paths])
            for row in rows
        ]
        jobs = [
            (study, splits, p, seed, [r for r in tuning if r.chosen and r.scenario == p.stem])
            for p in paths
            for seed in study.judging_seeds
        ]
        judged = [row for rows in processes.imap(_judge_job, jobs) for row in rows]

    plan = {
        "study": study.model_dump(mode="json"),
        "splits": splits.model_dump(mode="json"),
        "source_sha256": source_hash(),
        "scenarios": {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
    }
    digest = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:12]
    folder = output / f"{study.study_id}-{digest}"
    folder.mkdir(parents=True, exist_ok=True)
    _write_rows(folder / "tuning.csv", TuningRow, tuning)
    _write_rows(folder / "scores.csv", ScoreRow, judged, without="fit_seconds")
    # Timings differ between repeats, so they stay out of the reproducible files.
    times = defaultdict(list)
    for row in judged:
        if row.model != ORACLE and not row.calibrated:
            times[row.model].append(row.fit_seconds)
    write_json(
        folder / "environment.json",
        {
            "machine": platform.machine(),
            "workers": workers,
            "fit_seconds": {
                k: {"mean": float(np.mean(v)), "max": max(v)} for k, v in times.items()
            },
        },
    )
    (folder / "report.md").write_text(render(study, splits, tuning, judged))
    write_json(folder / "manifest.json", plan)
    return folder


def _write_rows(path: Path, kind: type[Any], rows: Sequence[Any], without: str = "") -> None:
    partial = path.with_name(path.name + ".partial")
    with partial.open("w", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[f.name for f in fields(kind) if f.name != without],
            extrasaction="ignore",
        )
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)
    os.replace(partial, path)


# --- report ----------------------------------------------------------------------------------


def _blocks(rows: Iterable[ScoreRow]) -> Floats:
    """Total loss per seed and day, in a fixed order."""
    found = {
        (row.seed, int(day)): loss
        for row in rows
        for day, loss in json.loads(row.daily_loss).items()
    }
    return np.array([found[key] for key in sorted(found)])


def render(
    study: ForecastStudy,
    splits: Splits,
    tuning: Sequence[TuningRow],
    judged: Sequence[ScoreRow],
) -> str:
    groups: dict[tuple[str, str, int, str, bool], list[ScoreRow]] = defaultdict(list)
    for row in judged:
        groups[row.scenario, row.profile, row.horizon_s, row.model, row.calibrated].append(row)
    series = list(dict.fromkeys((r.scenario, r.profile) for r in judged))
    kinds = list(study.candidates())
    learned = [k for k in kinds if k.startswith(("poisson", "tree"))]
    primary = study.primary_horizon_s

    def average(rows: Sequence[ScoreRow], name: str) -> float:
        return float(
            np.average([getattr(r, name) for r in rows], weights=[r.origins for r in rows])
        )

    first, last = splits.calibration_days
    lines = [
        f"# {study.study_id}",
        "",
        f"Simulated demand. Settings tuned on seed {study.tuning_seed}, judged on seeds "
        f"{list(study.judging_seeds)}, days {first:g} to {last:g}. Test days were not read.",
        "",
        f"## Forecast loss, {primary} seconds ahead",
        "Average pinball loss in requests; lower is better. No calibration. `true_rate` knows the "
        "hidden arrival rate, so no real model can be expected to reach it.",
        "",
        "| Demand | " + " | ".join(kinds) + f" | {ORACLE} | Chosen in tuning |",
        "|---" * (len(kinds) + 3) + "|",
    ]
    picks = {}
    for scenario, profile in series:
        mine = [r for r in tuning if (r.scenario, r.profile) == (scenario, profile)]
        picks[scenario, profile] = pick(study, mine)
        losses = [
            average(groups[scenario, profile, primary, kind, False], "loss")
            for kind in [*kinds, ORACLE]
        ]
        lines.append(
            f"| {scenario} ({profile}) | "
            + " | ".join(f"{loss:.4f}" for loss in losses)
            + f" | {picks[scenario, profile]} |"
        )

    lines += [
        "",
        f"## Improvement over `{study.baseline}`, {primary} seconds ahead",
        "Every learned model, whether or not it was chosen. 95% intervals in brackets.",
        "",
        "| Demand | " + " | ".join(learned) + f" | {ORACLE} |",
        "|---" * (len(learned) + 2) + "|",
    ]

    def skill(scenario: str, profile: str, horizon: int, kind: str) -> tuple[float, float, float]:
        base = _blocks(groups[scenario, profile, horizon, study.baseline, False])
        model = _blocks(groups[scenario, profile, horizon, kind, False])
        rng = stream(0, "bootstrap", scenario, profile, horizon)
        return scores.skill_interval(model, base, rng)

    for scenario, profile in series:
        cells = []
        for kind in learned:
            middle, low, high = skill(scenario, profile, primary, kind)
            cells.append(f"{middle:+.1%} ({low:+.1%} to {high:+.1%})")
        ideal = skill(scenario, profile, primary, ORACLE)[0]
        lines.append(f"| {scenario} ({profile}) | " + " | ".join(cells) + f" | {ideal:+.1%} |")

    lines += [
        "",
        f"## Chosen model over `{study.baseline}`, by horizon",
        "Loss reduction with a 95% interval from resampling whole days "
        f"({len(_blocks(groups[(*series[0], primary, kinds[0], False)]))} seed-days each). "
        "`true_rate` shows the most that could be gained.",
        "",
        "| Demand | Horizon | Chosen model | Improvement | 95% interval | true_rate |",
        "|---|---|---|---|---|---|",
    ]
    for scenario, profile in series:
        for horizon in study.horizons_s:
            chosen = picks[scenario, profile]
            middle, low, high = skill(scenario, profile, horizon, chosen)
            ideal = skill(scenario, profile, horizon, ORACLE)[0]
            lines.append(
                f"| {scenario} ({profile}) | {horizon} s | {chosen} | {middle:+.1%} "
                f"| {low:+.1%} to {high:+.1%} | {ideal:+.1%} |"
            )

    lines += [
        "",
        f"## Coverage of the 95% forecast, {primary} seconds ahead",
        "Share of outcomes at or below the forecast; 95% is ideal. Busy means the tenth of moments "
        "with the most recent demand.",
        "",
        "| Demand | Model | Before calibration | After | Busy, before | Busy, after "
        "| 99% forecast, after |",
        "|---|---|---|---|---|---|---|",
    ]
    for scenario, profile in series:
        for kind in dict.fromkeys([study.baseline, picks[scenario, profile]]):
            plain, fixed = (groups[scenario, profile, primary, kind, c] for c in (False, True))
            lines.append(
                f"| {scenario} ({profile}) | {kind} | {average(plain, 'cover_p95'):.1%} "
                f"| {average(fixed, 'cover_p95'):.1%} | {average(plain, 'busy_cover_p95'):.1%} "
                f"| {average(fixed, 'busy_cover_p95'):.1%} | {average(fixed, 'cover_p99'):.1%} |"
            )
    return "\n".join(lines) + "\n"
