"""Measure how long one forecast takes when made live, one decision at a time."""

import time
from pathlib import Path
from typing import Any

import numpy as np

from browserpool.evaluation.forecast_study import ForecastStudy, build_problem, load_series
from browserpool.evaluation.splits import Splits, load_yaml
from browserpool.forecasting.models import make_model

EXPERIMENTS = Path("configs/experiments")
SETTINGS: dict[str, dict[str, Any]] = {
    "ewma": {"half_life_s": 900},
    "poisson_linear": {"alpha": 0.01},
    "tree_poisson": {"num_leaves": 31, "min_data_in_leaf": 100, "relative": False},
    "tree_quantile": {"num_leaves": 31, "min_data_in_leaf": 100, "relative": False},
}


def main() -> None:
    study = ForecastStudy.model_validate(load_yaml(EXPERIMENTS / "forecasts-development.yaml"))
    splits = Splits.model_validate(load_yaml(EXPERIMENTS / study.splits))
    path = Path("configs/scenarios/w14-combined.yaml")
    history = load_series(path, 17, splits.validation_days[1])["standard"].history
    begin = time.perf_counter()
    problem = build_problem(study, splits, history, 17, 30)
    print(f"features for {len(problem.counts):,} moments: {time.perf_counter() - begin:.2f} s")
    moments = np.flatnonzero(problem.validation)[:300]
    for kind, settings in SETTINGS.items():
        model = make_model(kind, settings)
        model.fit(problem.table, problem.counts, problem.noise, problem.fit, problem.hold)
        times = []
        for moment in moments:
            row = problem.table.take(np.array([moment]))
            begin = time.perf_counter()
            model.predict(row)
            times.append((time.perf_counter() - begin) * 1000)
        p50, p95 = np.quantile(times, [0.5, 0.95])
        print(f"{kind:16} one prediction: p50 {p50:.3f} ms, p95 {p95:.3f} ms")


if __name__ == "__main__":
    main()
