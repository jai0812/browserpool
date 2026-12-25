"""Forecast inputs and targets, built so that nothing from the future can leak in.

An origin is a moment `k * bin` at which a forecast is made. Its features use only bins that
had closed and been published by then. Its target is the number of arrivals in the
`horizon` bins that follow.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
from numpy.typing import NDArray
from scipy.signal import lfilter

from browserpool.schemas import Int64Array
from browserpool.traces.generate import local_clock

FEATURE_VERSION = "1"
Floats = NDArray[np.float64]
Bools = NDArray[np.bool_]

LAGS = (1, 2, 4, 8, 16, 32)
HALF_LIVES_S = (60, 120, 300, 600, 900, 1800, 3600, 7200)
SEASON_DAYS = 7
DAY_S = 86_400


@dataclass(frozen=True, slots=True)
class History:
    """Arrival counts per bin. `observed` is false where the count is unknown, not zero."""

    start: datetime
    timezone: str
    bin_s: int
    counts: Int64Array
    observed: Bools
    lag_bins: int = 0
    """Bins of publication delay."""

    def __post_init__(self) -> None:
        if self.lag_bins < 0:
            raise ValueError("counts cannot be published before they happen")


@dataclass(frozen=True, slots=True)
class Feature:
    name: str
    unit: str
    group: str
    note: str


FEATURES = (
    *(Feature(f"lag_{i}", "arrivals/bin", "lag", f"{i} published bins ago") for i in LAGS),
    Feature("mean_1m", "arrivals/bin", "rolling", "mean of the last minute"),
    Feature("mean_5m", "arrivals/bin", "rolling", "mean of the last 5 minutes"),
    Feature("mean_15m", "arrivals/bin", "rolling", "mean of the last 15 minutes"),
    Feature("mean_60m", "arrivals/bin", "rolling", "mean of the last hour"),
    Feature("std_5m", "arrivals/bin", "rolling", "spread over 5 minutes"),
    Feature("std_60m", "arrivals/bin", "rolling", "spread over an hour"),
    Feature("max_5m", "arrivals/bin", "rolling", "largest bin in 5 minutes"),
    Feature("max_60m", "arrivals/bin", "rolling", "largest bin in an hour"),
    Feature("ewma_60", "arrivals/bin", "rolling", "decaying average, 1-minute half-life"),
    Feature("ewma_300", "arrivals/bin", "rolling", "decaying average, 5-minute half-life"),
    Feature("ewma_900", "arrivals/bin", "rolling", "decaying average, 15-minute half-life"),
    Feature("ewma_3600", "arrivals/bin", "rolling", "decaying average, 1-hour half-life"),
    Feature("burst", "ratio", "rolling", "last minute over last hour; missing if no demand"),
    Feature("hour", "hours", "calendar", "local hour of day"),
    Feature("hour_sin", "none", "calendar", "daily cycle"),
    Feature("hour_cos", "none", "calendar", "daily cycle"),
    Feature("weekday", "day", "calendar", "Monday is 0"),
    Feature("weekend", "flag", "calendar", "Saturday or Sunday"),
    Feature("day_ago", "arrivals/bin", "seasonal", "target window one local day earlier"),
    Feature("week_ago", "arrivals/bin", "seasonal", "target window seven local days earlier"),
    Feature("season", "arrivals/bin", "seasonal", "target window on recent days of this kind"),
    Feature("season_wide", "arrivals/bin", "seasonal", "same, widened by 15 minutes each way"),
    Feature("season_trend", "ratio", "seasonal", "usual change from the past hour to now"),
    Feature("missing_5m", "share", "missing", "share of the last 5 minutes unobserved"),
    Feature("staleness", "bins", "missing", "bins since the last observed count"),
)
FEATURE_NAMES = tuple(f.name for f in FEATURES)


@dataclass(frozen=True, slots=True)
class Table:
    """Features for every origin `0..n`, where `n` is the number of bins."""

    horizon: int
    columns: dict[str, Floats]
    """All inputs, including decaying averages used only by simple models."""

    def __len__(self) -> int:
        return len(self.columns["lag_1"])

    def matrix(self, names: tuple[str, ...] = FEATURE_NAMES) -> Floats:
        return np.column_stack([self.columns[name] for name in names])

    def take(self, rows: Bools | Int64Array) -> "Table":
        return Table(self.horizon, {name: column[rows] for name, column in self.columns.items()})


def build_features(history: History, horizon: int) -> Table:
    """Compute the inputs for every origin. `horizon` is in bins."""
    counts = np.where(history.observed, history.counts, 0).astype(np.float64)
    seen = history.observed.astype(np.float64)
    size = len(counts)
    total = np.concatenate([[0.0], np.cumsum(counts)])
    squares = np.concatenate([[0.0], np.cumsum(counts**2)])
    known = np.concatenate([[0.0], np.cumsum(seen)])
    per_minute = 60 // history.bin_s

    # `end[k]` is the number of bins published by origin k; features may use only those.
    origin = np.arange(size + 1)
    end = np.maximum(origin - history.lag_bins, 0)

    def window(cumulative: Floats, bins: int) -> Floats:
        result: Floats = cumulative[end] - cumulative[np.maximum(end - bins, 0)]
        return result

    def mean(bins: int) -> Floats:
        return _ratio(window(total, bins), window(known, bins))

    columns: dict[str, Floats] = {}
    values = np.where(history.observed, counts, np.nan)
    for lag in LAGS:
        columns[f"lag_{lag}"] = np.where(end >= lag, values[np.maximum(end - lag, 0)], np.nan)
    for name, minutes in (("1m", 1), ("5m", 5), ("15m", 15), ("60m", 60)):
        columns[f"mean_{name}"] = mean(minutes * per_minute)
    for name, minutes in (("5m", 5), ("60m", 60)):
        bins = minutes * per_minute
        variance = _ratio(window(squares, bins), window(known, bins)) - mean(bins) ** 2
        columns[f"std_{name}"] = np.sqrt(np.maximum(variance, 0))
        columns[f"max_{name}"] = _trailing_max(values, bins)[end]
    for half_life in HALF_LIVES_S:
        columns[f"ewma_{half_life}"] = _decaying_mean(
            counts, seen, 0.5 ** (history.bin_s / half_life)
        )[end]
    columns["burst"] = _ratio(columns["mean_1m"], columns["mean_60m"])

    seconds = (origin * history.bin_s).astype(np.float64)
    hour, weekday = local_clock(history.start, history.timezone, seconds)
    columns["hour"] = hour
    columns["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    columns["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    columns["weekday"] = weekday.astype(np.float64)
    columns["weekend"] = (weekday >= 5).astype(np.float64)
    columns.update(_seasonal(history, horizon, total, known, weekday >= 5))

    recent = 5 * per_minute
    available = np.minimum(end, recent)
    columns["missing_5m"] = 1 - _ratio(window(known, recent), available.astype(np.float64))
    last_seen = np.concatenate(
        [[-1], np.maximum.accumulate(np.where(history.observed, np.arange(size), -1))]
    )
    columns["staleness"] = np.where(last_seen[end] >= 0, origin - 1.0 - last_seen[end], np.nan)
    columns["last_seen"] = np.where(
        last_seen[end] >= 0, counts[np.maximum(last_seen[end], 0)] if size else 0, np.nan
    )
    return Table(horizon, columns)


def build_target(history: History, horizon: int) -> tuple[Floats, Bools]:
    """Return arrivals in `[k, k + horizon)` per origin, and whether each is fully known."""
    size = len(history.counts)
    total = np.concatenate([[0], np.cumsum(np.where(history.observed, history.counts, 0))])
    known = np.concatenate([[0], np.cumsum(history.observed)])
    first = np.arange(size + 1)
    last = np.minimum(first + horizon, size)
    complete = (first + horizon <= size) & (known[last] - known[first] == horizon)
    return (total[last] - total[first]).astype(np.float64), complete


def origins_between(history: History, first_day: float, last_day: float, purge_s: float) -> Bools:
    """Select origins in a span of days, dropping those whose target nears its end."""
    seconds = np.arange(len(history.counts) + 1) * history.bin_s
    selected: Bools = (seconds >= first_day * DAY_S) & (seconds <= last_day * DAY_S - purge_s)
    return selected


def _ratio(top: Floats, bottom: Floats) -> Floats:
    result: Floats = np.divide(top, bottom, out=np.full(len(top), np.nan), where=bottom > 0)
    return result


def _trailing_max(values: Floats, bins: int) -> Floats:
    """Entry `j` is the largest observed value in the `bins` bins before bin `j`."""
    padded = np.concatenate([np.full(bins, -np.inf), np.where(np.isnan(values), -np.inf, values)])
    largest = np.lib.stride_tricks.sliding_window_view(padded, bins).max(axis=1)
    return np.where(np.isinf(largest), np.nan, largest)


def _decaying_mean(counts: Floats, seen: Floats, keep: float) -> Floats:
    """Entry `j` averages the observed bins before bin `j`, weighting recent ones more."""
    top = np.asarray(lfilter([1.0], [1.0, -keep], counts), dtype=np.float64)
    weight = np.asarray(lfilter([1.0], [1.0, -keep], seen), dtype=np.float64)
    return np.concatenate([[np.nan], _ratio(top, weight)])


def _offset_bins(history: History, size: int) -> Int64Array:
    """Local clock offset from UTC at each origin, in bins."""
    zone = ZoneInfo(history.timezone)
    per_quarter = 900 // history.bin_s
    offsets = []
    for quarter in range(size // per_quarter + 1):
        moment = (history.start + timedelta(seconds=quarter * 900)).astimezone(zone)
        offset = moment.utcoffset()
        offsets.append(round(offset.total_seconds() / history.bin_s) if offset else 0)
    return np.repeat(np.array(offsets, dtype=np.int64), per_quarter)[:size]


def _seasonal(
    history: History, horizon: int, total: Floats, known: Floats, weekend: Bools
) -> dict[str, Floats]:
    """Demand at the same local time on earlier days.

    The latest bin used is at least 22 hours old, so it was always published in time.
    """
    size = len(total)
    per_day = DAY_S // history.bin_s
    margin = 15 * 60 // history.bin_s
    hour = 3600 // history.bin_s
    if horizon + margin + history.lag_bins > hour:
        raise ValueError("the horizon and delay are too long for the seasonal features")
    origin = np.arange(size)
    offset = _offset_bins(history, size)

    def rate(first: Int64Array, bins: int) -> Floats:
        """Mean per bin over `[first, first + bins)`, or missing unless all bins are known."""
        inside = first >= 0
        begin = np.maximum(first, 0)
        finish = np.minimum(begin + bins, size - 1)
        complete = inside & (known[finish] - known[begin] == bins)
        return np.where(complete, (total[finish] - total[begin]) / bins, np.nan)

    sums = {name: np.zeros(size) for name in ("season", "season_wide", "before")}
    days = {name: np.zeros(size) for name in sums}
    result: dict[str, Floats] = {}
    for day in range(1, SEASON_DAYS + 1):
        rough = origin - day * per_day
        then = rough + offset - offset[np.maximum(rough, 0)]  # Same local time, across DST.
        same_kind = (rough >= 0) & (weekend[np.maximum(rough, 0)] == weekend)
        exact = rate(then, horizon)
        if day == 1:
            result["day_ago"] = exact
        if day == SEASON_DAYS:
            result["week_ago"] = exact
        for name, values in (
            ("season", exact),
            ("season_wide", rate(then - margin, horizon + 2 * margin)),
            ("before", rate(then - hour, hour)),
        ):
            use = same_kind & ~np.isnan(values)
            sums[name][use] += values[use]
            days[name][use] += 1
    result["season"] = _ratio(sums["season"], days["season"])
    result["season_wide"] = _ratio(sums["season_wide"], days["season_wide"])
    result["season_trend"] = _ratio(
        result["season_wide"], np.nan_to_num(_ratio(sums["before"], days["before"]))
    )
    return result
