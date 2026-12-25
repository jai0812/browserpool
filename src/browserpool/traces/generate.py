"""Seeded synthetic demand.

The arrival rate is constant within each short bin, so a Poisson count per bin with uniform
offsets inside the bin is an exact sample of that process.
"""

from datetime import datetime, timedelta
from math import ceil
from zoneinfo import ZoneInfo

import numpy as np
from numpy.typing import NDArray

from browserpool.config import US, Arrivals, Batch, Scenario, to_us
from browserpool.randomness import stream
from browserpool.schemas import NEVER, Int8Array, Int64Array, Trace
from browserpool.traces.validate import validate

GENERATOR_VERSION = "1"
DAY_S = 86_400
FloatArray = NDArray[np.float64]


def generate(scenario: Scenario, seed: int) -> Trace:
    """Build the offered-demand trace for a scenario and seed."""
    config = scenario.trace
    horizon_us = to_us(config.horizon_days * DAY_S)
    arrival_us = _arrival_times(config.arrivals, config.start, horizon_us, seed)
    size = len(arrival_us)

    def rng(purpose: str) -> np.random.Generator:
        return stream(seed, "trace", purpose)

    dwell = config.dwell
    long_share = np.full(size, dwell.long_share)
    if dwell.shift is not None:
        long_share[arrival_us >= to_us(dwell.shift.at_day * DAY_S)] = dwell.shift.long_share
    dwell_us = np.where(
        rng("dwell-kind").random(size) < long_share,
        dwell.long.sample_us(rng("dwell-long"), size),
        dwell.short.sample_us(rng("dwell-short"), size),
    )

    # A cancellation needs a positive delay: a client cannot cancel before asking.
    cancel_us = np.maximum(config.cancellation.after.sample_us(rng("cancel-after"), size), 1)
    cancels = rng("cancels").random(size) < config.cancellation.probability
    timeouts_us = np.array([to_us(t) for t in config.requested_timeouts_s], dtype=np.int64)

    trace = Trace(
        scenario_id=scenario.scenario_id,
        seed=seed,
        start=config.start,
        horizon_us=horizon_us,
        profiles=tuple(config.profile_shares),
        tenants=tuple(config.tenant_shares),
        arrival_us=arrival_us,
        dwell_us=dwell_us,
        deadline_us=np.full(size, to_us(config.deadline_s), dtype=np.int64),
        cancel_us=np.where(cancels, cancel_us, NEVER),
        timeout_us=timeouts_us[rng("timeout").integers(0, len(timeouts_us), size)],
        profile=_categories(rng("profile"), config.profile_shares, size),
        tenant=_categories(rng("tenant"), config.tenant_shares, size),
    )
    validate(trace)
    return trace


def expected_arrivals(scenario: Scenario, seed: int, bin_s: float) -> FloatArray:
    """Return the true mean arrivals per bin, including hidden bursts and surges.

    Only the generator can know this. It exists to show how much of a forecast's error is
    unavoidable, and must never reach a model or policy.
    """
    config = scenario.trace
    arrivals = config.arrivals
    fine_s = arrivals.rate_bin_s
    group = round(bin_s / fine_s)
    if abs(group * fine_s - bin_s) > 1e-9:
        raise ValueError("bin_s must be a whole number of rate bins")
    horizon_us = to_us(config.horizon_days * DAY_S)
    bins = ceil(horizon_us / to_us(fine_s))
    mean = _rate_per_s(arrivals, config.start, bins, seed) * fine_s
    edges = np.arange(bins + 1) * fine_s
    for batch in arrivals.batches:
        for at_us in _batch_starts(batch, config.start, horizon_us, arrivals.timezone):
            # Each batch spreads its requests evenly from its start.
            done = np.clip((edges - at_us / US) / batch.spread_s, 0, 1)
            mean += batch.size * np.diff(done)
    usable = bins // group * group
    totals: FloatArray = mean[:usable].reshape(-1, group).sum(axis=1)
    return totals


def _categories(rng: np.random.Generator, shares: dict[str, float], size: int) -> Int8Array:
    weights = np.array(list(shares.values()))
    return rng.choice(len(weights), size=size, p=weights / weights.sum()).astype(np.int8)


def _arrival_times(config: Arrivals, start: datetime, horizon_us: int, seed: int) -> Int64Array:
    bin_us = to_us(config.rate_bin_s)
    bins = ceil(horizon_us / bin_us)
    rate = _rate_per_s(config, start, bins, seed)
    counts = stream(seed, "arrivals", "counts").poisson(rate * config.rate_bin_s)
    offsets = stream(seed, "arrivals", "offsets").integers(0, bin_us, int(counts.sum()))
    organic = np.repeat(np.arange(bins, dtype=np.int64) * bin_us, counts) + offsets

    batch_rng = stream(seed, "arrivals", "batches")
    jobs = [
        at_us + batch_rng.integers(0, to_us(batch.spread_s), batch.size)
        for batch in config.batches
        for at_us in _batch_starts(batch, start, horizon_us, config.timezone)
    ]
    times = np.sort(np.concatenate([organic, *jobs])).astype(np.int64)
    return times[times < horizon_us]


def _batch_starts(batch: Batch, start: datetime, horizon_us: int, timezone: str) -> list[int]:
    zone = ZoneInfo(timezone)
    first = start.astimezone(zone).date()
    starts = []
    for day in range(horizon_us // (DAY_S * US) + 2):
        date = first + timedelta(days=day)
        if date.weekday() not in batch.weekdays:
            continue
        local = datetime(date.year, date.month, date.day, batch.hour, batch.minute, tzinfo=zone)
        at_us = to_us(local.timestamp() - start.timestamp())
        if 0 <= at_us < horizon_us:
            starts.append(at_us)
    return starts


def local_clock(
    start: datetime, timezone: str, seconds: FloatArray
) -> tuple[FloatArray, Int64Array]:
    """Return local hour of day and weekday (Monday is 0), following daylight saving.

    The UTC offset is looked up every quarter hour, which covers every real transition when
    `start` falls on a quarter hour.
    """
    zone = ZoneInfo(timezone)
    quarter = 900
    lookups = [
        (start + timedelta(seconds=q * quarter)).astimezone(zone).utcoffset()
        for q in range(int(seconds[-1] // quarter) + 1 if len(seconds) else 0)
    ]
    offsets = np.array([o.total_seconds() if o else 0.0 for o in lookups])
    index = (seconds // quarter).astype(np.int64)
    local = start.timestamp() + seconds + (offsets[index] if len(seconds) else 0.0)
    hour = local % DAY_S / 3600
    weekday = (local // DAY_S + 3).astype(np.int64) % 7  # 1 January 1970 was a Thursday
    return hour, weekday


def _rate_per_s(config: Arrivals, start: datetime, bins: int, seed: int) -> FloatArray:
    seconds = np.arange(bins, dtype=np.float64) * config.rate_bin_s
    hour, weekday = local_clock(start, config.timezone, seconds)

    rate = np.full(bins, config.base_rate_per_s)
    rate *= 1 + config.daily_amplitude * np.cos(2 * np.pi * (hour - config.peak_hour) / 24)
    rate[weekday >= 5] *= config.weekend_factor
    if config.step is not None:
        rate[seconds >= config.step.at_day * DAY_S] *= config.step.factor
    if config.overdispersion_shape is not None:
        block = (seconds // config.overdispersion_block_s).astype(np.int64)
        shape = config.overdispersion_shape
        rng = stream(seed, "arrivals", "overdispersion")
        rate *= rng.gamma(shape, 1 / shape, int(block[-1]) + 1)[block]
    if config.bursts is not None:
        rng = stream(seed, "arrivals", "bursts")
        rate[_burst_mask(config, seconds, rng)] *= config.bursts.factor
    if config.pulses is not None:
        rng = stream(seed, "arrivals", "pulses")
        span_s = bins * config.rate_bin_s
        number = rng.poisson(config.pulses.per_day * span_s / DAY_S)
        for begin in np.sort(rng.uniform(0, span_s, number)):
            inside = slice(*np.searchsorted(seconds, [begin, begin + config.pulses.duration_s]))
            rate[inside] *= config.pulses.factor
    if config.quiet_hours is not None:
        quiet = config.quiet_hours
        rate[(hour >= quiet.start_hour) & (hour < quiet.end_hour)] = 0.0
    return rate


def _burst_mask(
    config: Arrivals, seconds: FloatArray, rng: np.random.Generator
) -> NDArray[np.bool_]:
    """Sample the Markov state at each bin start, beginning from the long-run proportions."""
    assert config.bursts is not None  # noqa: S101 - narrows the type for mypy
    means = (config.bursts.mean_calm_s, config.bursts.mean_burst_s)
    span_s = len(seconds) * config.rate_bin_s
    state = int(rng.random() < means[1] / sum(means))
    first = state
    edges = []
    now = 0.0
    while now < span_s:
        now += rng.exponential(means[state])
        edges.append(now)
        state = 1 - state
    in_burst: NDArray[np.bool_] = (np.searchsorted(edges, seconds, side="right") + first) % 2 == 1
    return in_burst
