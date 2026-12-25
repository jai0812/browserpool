"""Forecast models, from a constant to boosted trees, behind one interface.

Counts are small whole numbers, for which quantiles jump. So every model predicts quantiles of
a smoothed count: the count plus uniform noise in [0, 1). `to_counts` turns those back into
whole requests exactly (Machado and Santos Silva, 2005).
"""

import json
from abc import ABC, abstractmethod
from importlib.metadata import version
from pathlib import Path
from typing import Any, ClassVar, Self

import lightgbm as lgb
import numpy as np
from sklearn.linear_model import PoissonRegressor

from browserpool.forecasting.features import (
    FEATURE_NAMES,
    FEATURE_VERSION,
    FEATURES,
    Bools,
    Floats,
    Table,
)

MODEL_VERSION = 1
QUANTILES = (0.5, 0.8, 0.9, 0.95, 0.99)
Settings = dict[str, Any]


def to_counts(smoothed: Floats) -> Floats:
    """Convert quantiles of the smoothed count into quantiles of the count itself."""
    counts: Floats = np.maximum(np.ceil(smoothed - 1), 0)
    return counts


class IncompatibleModelError(ValueError):
    """The saved model does not match this version of the features or quantiles."""


class Forecaster(ABC):
    """One model for one horizon.

    `fit` receives two consecutive spans. The later one (`hold`) is used to stop training
    early or to measure spread; then the model is refitted on both.
    """

    kind: ClassVar[str]

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.horizon = 0

    def fit(self, table: Table, counts: Floats, noise: Floats, fit: Bools, hold: Bools) -> Self:
        if not fit.any() or not hold.any():
            raise ValueError("both training spans need at least one usable origin")
        if np.isnan(counts[fit | hold]).any():
            raise ValueError("training targets must be known")
        self.horizon = table.horizon
        self._fit(table, counts, noise, fit, hold)
        return self

    def predict(self, table: Table) -> Floats:
        """Return smoothed quantiles, one column per level, never decreasing across columns."""
        if table.horizon != self.horizon:
            raise ValueError(f"the model predicts {self.horizon} bins, not {table.horizon}")
        return np.sort(self.raw(table), axis=1)

    @abstractmethod
    def _fit(
        self, table: Table, counts: Floats, noise: Floats, fit: Bools, hold: Bools
    ) -> None: ...

    @abstractmethod
    def raw(self, table: Table) -> Floats:
        """Quantiles before any crossing is repaired."""

    def mean(self, table: Table) -> Floats | None:
        """The expected count, where the model has one."""
        return None

    @abstractmethod
    def _state(self) -> dict[str, Any]: ...

    @abstractmethod
    def _restore(self, state: dict[str, Any]) -> None: ...

    def save(self, path: Path, **provenance: Any) -> None:
        """Write readable JSON. Nothing in the file is executed on loading."""
        content = {
            "model_version": MODEL_VERSION,
            "feature_version": FEATURE_VERSION,
            "features": list(FEATURE_NAMES),
            "quantiles": list(QUANTILES),
            "kind": self.kind,
            "settings": self.settings,
            "horizon": self.horizon,
            "packages": {p: version(p) for p in ("numpy", "lightgbm", "scikit-learn")},
            "provenance": provenance,
            "state": self._state(),
        }
        partial = path.with_name(path.name + ".partial")
        partial.write_text(json.dumps(content))
        partial.replace(path)


def load_model(path: Path) -> Forecaster:
    content = json.loads(path.read_text())
    expected = {
        "model_version": MODEL_VERSION,
        "feature_version": FEATURE_VERSION,
        "features": list(FEATURE_NAMES),
        "quantiles": list(QUANTILES),
    }
    for key, value in expected.items():
        if content.get(key) != value:
            raise IncompatibleModelError(f"{key} does not match this version")
    model = make_model(content["kind"], content["settings"])
    model.horizon = content["horizon"]
    model._restore(content["state"])
    return model


# --- models of the mean ----------------------------------------------------------------------


class MeanForecaster(Forecaster):
    """Predicts a mean, then adds the spread seen in the held-out span.

    Spread is measured relative to `sqrt(mean + 1)`, separately for low to high predictions,
    because busy periods vary more.
    """

    GROUPS = 8

    def _fit(self, table: Table, counts: Floats, noise: Floats, fit: Bools, hold: Bools) -> None:
        self._level = float(counts[fit].mean())
        if self._level > 0:
            self._fit_mean(table, counts, fit, hold)
        mean = self.mean(table)[hold]
        error = (counts[hold] + noise[hold] - mean) / np.sqrt(mean + 1)
        shares = np.linspace(0, 1, self.GROUPS + 1)[1:-1]
        # Repeated edges mean many equal predictions; merge those groups.
        self._edges = np.unique(np.quantile(mean, shares, method="higher"))
        group = np.searchsorted(self._edges, mean, side="left")
        overall = np.quantile(error, QUANTILES)
        self._spread = np.array(
            [
                np.quantile(error[group == g], QUANTILES) if np.sum(group == g) >= 500 else overall
                for g in range(len(self._edges) + 1)
            ]
        )
        self._level = float(counts[fit | hold].mean())
        if self._level > 0:
            self._refit_mean(table, counts, fit | hold)

    def raw(self, table: Table) -> Floats:
        mean = self.mean(table)
        group = np.searchsorted(self._edges, mean, side="left")
        result: Floats = mean[:, None] + self._spread[group] * np.sqrt(mean + 1)[:, None]
        return result

    def mean(self, table: Table) -> Floats:
        if self._level == 0:  # No demand was ever seen, so there was nothing to fit.
            return np.zeros(len(table))
        estimate = self._mean(table)
        return np.maximum(np.where(np.isfinite(estimate), estimate, self._level), 0)

    # Simple models have nothing to learn beyond the average level and the spread.
    def _fit_mean(self, table: Table, counts: Floats, fit: Bools, hold: Bools) -> None:
        self._refit_mean(table, counts, fit)

    def _refit_mean(self, table: Table, counts: Floats, rows: Bools) -> None:
        return

    @abstractmethod
    def _mean(self, table: Table) -> Floats: ...

    def _state(self) -> dict[str, Any]:
        return {
            "level": self._level,
            "edges": self._edges.tolist(),
            "spread": self._spread.tolist(),
        }

    def _restore(self, state: dict[str, Any]) -> None:
        self._level = state["level"]
        self._edges = np.array(state["edges"], dtype=np.float64)
        self._spread = np.array(state["spread"], dtype=np.float64)


class ConstantModel(MeanForecaster):
    """The average training demand, always."""

    kind = "constant"

    def _mean(self, table: Table) -> Floats:
        return np.full(len(table), self._level)


class PersistenceModel(MeanForecaster):
    """M0: the latest observed bin continues."""

    kind = "persistence"

    def _mean(self, table: Table) -> Floats:
        return table.columns["last_seen"] * table.horizon


class SeasonalNaiveModel(MeanForecaster):
    """M1: the same local time earlier, or persistence without that history."""

    kind = "seasonal_naive"

    def _mean(self, table: Table) -> Floats:
        past = table.columns[self.settings["from"]]
        return np.where(np.isnan(past), table.columns["last_seen"], past) * table.horizon


class EwmaModel(MeanForecaster):
    """M2: a decaying average, as used by the target-tracking policy."""

    kind = "ewma"

    def _mean(self, table: Table) -> Floats:
        return table.columns[f"ewma_{self.settings['half_life_s']}"] * table.horizon


class PoissonLinearModel(MeanForecaster):
    """M3: Poisson regression on the logarithms of recent and seasonal demand."""

    kind = "poisson_linear"
    LINEAR = ("hour_sin", "hour_cos", "weekend", "missing_5m")
    LOGGED = tuple(
        f.name for f in FEATURES if f.unit in ("arrivals/bin", "ratio") and f.name != "burst"
    )

    def _design(self, table: Table) -> Floats:
        logged = np.log1p(table.matrix(self.LOGGED))
        return np.column_stack([logged, table.matrix(self.LINEAR)])

    def _refit_mean(self, table: Table, counts: Floats, rows: Bools) -> None:
        design = self._design(table.take(rows))
        # A column can be empty, such as last week's demand during the first week.
        empty = np.isnan(design).all(axis=0)
        self._fill = np.zeros(design.shape[1])
        self._fill[~empty] = np.nanmedian(design[:, ~empty], axis=0)
        design = np.where(np.isnan(design), self._fill, design)
        self._center = design.mean(axis=0)
        scale = design.std(axis=0)
        self._scale = np.where(scale > 0, scale, 1.0)
        model = PoissonRegressor(alpha=self.settings["alpha"], solver="newton-cholesky")
        model.fit((design - self._center) / self._scale, counts[rows])
        self._weights = model.coef_
        self._intercept = float(model.intercept_)

    def _mean(self, table: Table) -> Floats:
        design = self._design(table)
        design = np.where(np.isnan(design), self._fill, design)
        score = (design - self._center) / self._scale @ self._weights + self._intercept
        mean: Floats = np.exp(np.minimum(score, 12))  # A bound far above any feasible demand.
        return mean

    def _state(self) -> dict[str, Any]:
        if self._level == 0:
            return super()._state()
        return {
            **super()._state(),
            "fill": self._fill.tolist(),
            "center": self._center.tolist(),
            "scale": self._scale.tolist(),
            "weights": self._weights.tolist(),
            "intercept": self._intercept,
        }

    def _restore(self, state: dict[str, Any]) -> None:
        super()._restore(state)
        if self._level == 0:
            return
        for name in ("fill", "center", "scale", "weights"):
            setattr(self, f"_{name}", np.array(state[name], dtype=np.float64))
        self._intercept = state["intercept"]


# --- boosted trees ---------------------------------------------------------------------------

MAX_ROUNDS = 400


def _tree_parameters(settings: Settings, **objective: Any) -> dict[str, Any]:
    return {
        **objective,
        "learning_rate": 0.05,
        "num_leaves": settings["num_leaves"],
        "min_data_in_leaf": settings["min_data_in_leaf"],
        "feature_fraction": 0.8,
        "lambda_l2": 1.0,
        "feature_pre_filter": False,
        "deterministic": True,
        "force_row_wise": True,
        "num_threads": 1,
        "seed": 0,
        "verbosity": -1,
    }


def _recent_level(table: Table) -> Floats:
    """Recent demand over the horizon, used to express targets relative to current load."""
    recent: Floats = np.nan_to_num(table.columns["ewma_300"]) * table.horizon
    return recent


def _train(parameters: dict[str, Any], train: lgb.Dataset, valid: lgb.Dataset) -> int:
    """Return the number of rounds that did best on the later span."""
    booster = lgb.train(
        parameters,
        train,
        num_boost_round=MAX_ROUNDS,
        valid_sets=[valid],
        callbacks=[lgb.early_stopping(30, verbose=False)],
    )
    return max(int(booster.best_iteration), 1)


class TreeMeanModel(MeanForecaster):
    """M4: LightGBM with a Poisson objective."""

    kind = "tree_poisson"
    _rounds = 50  # Used only if the first span had no demand to learn from.

    def _offset(self, table: Table) -> Floats | None:
        return np.log(_recent_level(table) + 0.1) if self.settings["relative"] else None

    def _data(self, table: Table, counts: Floats, rows: Bools) -> tuple[Floats, Floats, Any]:
        part = table.take(rows)
        return part.matrix(), counts[rows], self._offset(part)

    def _fit_mean(self, table: Table, counts: Floats, fit: Bools, hold: Bools) -> None:
        parameters = _tree_parameters(self.settings, objective="poisson")
        x, y, offset = self._data(table, counts, fit)
        train = lgb.Dataset(x, y, init_score=offset, params=parameters)
        x, y, offset = self._data(table, counts, hold)
        valid = lgb.Dataset(x, y, init_score=offset, reference=train)
        self._rounds = _train(parameters, train, valid)
        self._refit_mean(table, counts, fit)

    def _refit_mean(self, table: Table, counts: Floats, rows: Bools) -> None:
        parameters = _tree_parameters(self.settings, objective="poisson")
        x, y, offset = self._data(table, counts, rows)
        data = lgb.Dataset(x, y, init_score=offset, params=parameters)
        self._booster = lgb.train(parameters, data, num_boost_round=self._rounds)

    def _mean(self, table: Table) -> Floats:
        offset = self._offset(table)
        score = np.asarray(self._booster.predict(table.matrix(), raw_score=True, num_threads=1))
        if offset is not None:
            score = score + offset
        mean: Floats = np.exp(np.minimum(score, 12))
        return mean

    def _state(self) -> dict[str, Any]:
        if self._level == 0:
            return super()._state()
        return {
            **super()._state(),
            "rounds": self._rounds,
            "booster": self._booster.model_to_string(),
        }

    def _restore(self, state: dict[str, Any]) -> None:
        super()._restore(state)
        if self._level == 0:
            return
        self._rounds = state["rounds"]
        self._booster = lgb.Booster(model_str=state["booster"])


class TreeQuantileModel(Forecaster):
    """M5: one LightGBM model per quantile.

    With `relative`, the target is the distance from recent demand in units of its square
    root. Trees cannot predict beyond the values they were trained on, so this lets the model
    follow demand to levels it has never seen.
    """

    kind = "tree_quantile"

    def _frame(self, table: Table) -> tuple[Floats, Floats]:
        if not self.settings["relative"]:
            return np.zeros(len(table)), np.ones(len(table))
        level = _recent_level(table)
        return level, np.sqrt(level + 1)

    def _fit(self, table: Table, counts: Floats, noise: Floats, fit: Bools, hold: Bools) -> None:
        def data(rows: Bools) -> tuple[Floats, Floats]:
            part = table.take(rows)
            center, scale = self._frame(part)
            return part.matrix(), (counts[rows] + noise[rows] - center) / scale

        shared = _tree_parameters(self.settings)
        train = lgb.Dataset(*data(fit), params=shared, free_raw_data=False)
        valid = lgb.Dataset(*data(hold), reference=train, free_raw_data=False)
        everything = lgb.Dataset(*data(fit | hold), params=shared, free_raw_data=False)
        self._rounds, self._boosters = [], []
        for level in QUANTILES:
            parameters = _tree_parameters(self.settings, objective="quantile", alpha=level)
            rounds = _train(parameters, train, valid)
            self._rounds.append(rounds)
            self._boosters.append(lgb.train(parameters, everything, num_boost_round=rounds))

    def raw(self, table: Table) -> Floats:
        center, scale = self._frame(table)
        x = table.matrix()
        columns = [center + scale * np.asarray(b.predict(x, num_threads=1)) for b in self._boosters]
        return np.column_stack(columns)

    def _state(self) -> dict[str, Any]:
        return {"rounds": self._rounds, "boosters": [b.model_to_string() for b in self._boosters]}

    def _restore(self, state: dict[str, Any]) -> None:
        self._rounds = state["rounds"]
        self._boosters = [lgb.Booster(model_str=text) for text in state["boosters"]]


MODELS: dict[str, type[Forecaster]] = {
    model.kind: model
    for model in (
        ConstantModel,
        PersistenceModel,
        SeasonalNaiveModel,
        EwmaModel,
        PoissonLinearModel,
        TreeMeanModel,
        TreeQuantileModel,
    )
}


def make_model(kind: str, settings: Settings) -> Forecaster:
    if kind not in MODELS:
        raise ValueError(f"unknown model {kind!r}; choose from {sorted(MODELS)}")
    return MODELS[kind](settings)
