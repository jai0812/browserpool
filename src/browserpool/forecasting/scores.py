"""Forecast scores. A score that is undefined is None, never zero."""

import numpy as np

from browserpool.forecasting.features import Floats


def pinball(actual: Floats, forecast: Floats, level: float) -> Floats:
    """Loss per forecast. Too low costs `level` per request; too high costs `1 - level`."""
    error = actual - forecast
    loss: Floats = np.maximum(level * error, (level - 1) * error)
    return loss


def coverage(actual: Floats, forecast: Floats) -> float | None:
    """Share of outcomes at or below the forecast."""
    return float(np.mean(actual <= forecast)) if len(actual) else None


def mae(actual: Floats, forecast: Floats) -> float | None:
    return float(np.mean(np.abs(actual - forecast))) if len(actual) else None


def rmse(actual: Floats, forecast: Floats) -> float | None:
    return float(np.sqrt(np.mean((actual - forecast) ** 2))) if len(actual) else None


def bias(actual: Floats, forecast: Floats) -> float | None:
    """Positive when forecasts are too high."""
    return float(np.mean(forecast - actual)) if len(actual) else None


def wape(actual: Floats, forecast: Floats) -> float | None:
    total = float(np.sum(np.abs(actual)))
    return float(np.sum(np.abs(actual - forecast))) / total if total > 0 else None


def mase(actual: Floats, forecast: Floats, naive_error: float | None) -> float | None:
    """Error relative to a naive forecast's training error."""
    error = mae(actual, forecast)
    return error / naive_error if error is not None and naive_error else None


def skill_interval(
    model: Floats, baseline: Floats, rng: np.random.Generator, repeats: int = 4000
) -> tuple[float, float, float]:
    """Return the loss reduction against a baseline with a 95% interval.

    Inputs are total losses per independent block (such as a seed and day), in the same order.
    Blocks are resampled in pairs. Resampling single forecasts would ignore that neighbouring
    forecasts are alike, and make the interval far too narrow.
    """
    if len(model) != len(baseline) or len(model) < 2:
        raise ValueError("need the same two or more blocks for both forecasts")
    picks = rng.integers(0, len(model), (repeats, len(model)))
    skill = 1 - model[picks].sum(axis=1) / baseline[picks].sum(axis=1)
    low, high = np.quantile(skill, [0.025, 0.975])
    return float(1 - model.sum() / baseline.sum()), float(low), float(high)
