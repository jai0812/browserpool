"""P5 and P6: keep enough spares for the demand forecast over the lead time.

`PointDemand` uses the same formula as target tracking and differs only in where the expected
demand comes from. That makes the two policies a direct test of what forecasting is worth.
"""

from collections import Counter
from dataclasses import dataclass
from math import ceil, isfinite, sqrt
from statistics import NormalDist

import numpy as np

from browserpool.config import US
from browserpool.controller.baselines import TargetTrackingPolicy, _PerProfile
from browserpool.controller.forecast import Floats, ForecastTape, ProfileForecast
from browserpool.controller.pool import PoolSettings, WarmPool
from browserpool.schemas import ProfileObservation

MAX_HELD_US = 120 * US
"""How long the last good forecast may stand in while counts are missing."""


@dataclass(frozen=True, slots=True)
class PointDemand:
    """Expected demand plus `safety` standard deviations of Poisson demand."""

    safety: float
    buffer: int = 0

    def series(self, forecast: ProfileForecast, levels: tuple[float, ...]) -> Floats:
        return forecast.mean

    def spares(self, demand: float) -> int:
        return ceil(demand + self.safety * sqrt(demand)) + self.buffer


@dataclass(frozen=True, slots=True)
class QuantileDemand:
    """Demand that is exceeded with probability `1 - level`.

    Levels between those of the model are interpolated on the normal scale. Levels outside
    them are extrapolated on it, which is an approximation.
    """

    level: float
    buffer: int = 0

    @property
    def safety(self) -> float:
        return NormalDist().inv_cdf(self.level)

    def series(self, forecast: ProfileForecast, levels: tuple[float, ...]) -> Floats:
        scores = [NormalDist().inv_cdf(q) for q in levels]
        upper = min(max(int(np.searchsorted(scores, self.safety)), 1), len(scores) - 1)
        share = (self.safety - scores[upper - 1]) / (scores[upper] - scores[upper - 1])
        low, high = forecast.quantiles[:, :, upper - 1], forecast.quantiles[:, :, upper]
        with np.errstate(invalid="ignore"):  # Bad values are caught when they are used.
            result: Floats = low + share * (high - low)
        return result

    def spares(self, demand: float) -> int:
        # The model predicts the count plus noise in [0, 1); this recovers the whole count.
        return max(ceil(demand - 1), 0) + self.buffer


Demand = PointDemand | QuantileDemand


def fallback_policy(settings: PoolSettings, demand: Demand) -> TargetTrackingPolicy:
    """Target tracking, more cautious than the policy it replaces.

    It takes over when a forecast is missing, out of date or invalid.
    """
    return TargetTrackingPolicy(
        settings, half_life_s=300, safety=max(demand.safety, 2.0), buffer=demand.buffer + 1
    )


def matched_policy(settings: PoolSettings, demand: Demand) -> TargetTrackingPolicy:
    """Target tracking with the same reserve.

    It takes over when a working model has lately done worse than a moving average. Extra
    caution would be wasted then, because recent demand is known.
    """
    return TargetTrackingPolicy(
        settings, half_life_s=300, safety=max(demand.safety, 0.0), buffer=demand.buffer
    )


class PredictivePolicy(_PerProfile):
    """Follows the forecast, or target tracking when the forecast cannot be trusted."""

    def __init__(
        self, settings: PoolSettings, tape: ForecastTape | None, demand: Demand, guard: bool = True
    ) -> None:
        super().__init__(settings)
        self._demand = demand
        self._guard = guard
        self._fallback = fallback_policy(settings, demand)
        self._matched = matched_policy(settings, demand)
        self._forecasts = dict(tape.profiles) if tape else {}
        self._horizons = np.array(tape.horizons_us, dtype=np.float64) if tape else np.empty(0)
        self._series = (
            {name: demand.series(f, tape.levels) for name, f in tape.profiles.items()}
            if tape
            else {}
        )
        self._last_good: dict[str, int] = {}
        self.reasons: Counter[str] = Counter()

    def _inventory(
        self, name: str, seen: ProfileObservation, pool: WarmPool, now_us: int
    ) -> tuple[int, str]:
        # Both stand-ins always watch demand, so that they are ready to take over at once.
        cautious, _ = self._fallback._inventory(name, seen, pool, now_us)
        matched, _ = self._matched._inventory(name, seen, pool, now_us)
        demand, reason = self._forecast(name, pool.boots.lead_us, now_us)
        self.reasons[reason] += 1
        if demand is not None:
            return self._demand.spares(demand), reason
        return (matched if reason == "fallback-drift" else cautious), reason

    def _forecast(self, name: str, lead_us: int, now_us: int) -> tuple[float | None, str]:
        tick = now_us // self._settings.interval_us
        forecast = self._forecasts.get(name)
        if forecast is None or tick >= len(forecast.fresh):
            return None, "fallback-missing"
        if self._guard and forecast.drifted[tick]:
            return None, "fallback-drift"
        reason = "forecast"
        if not forecast.fresh[tick]:
            last = self._last_good.get(name)
            if last is None or (tick - last) * self._settings.interval_us > MAX_HELD_US:
                return None, "fallback-stale"
            tick, reason = last, "forecast-held"

        row = self._series[name][tick]
        demand = float(np.interp(lead_us, self._horizons, row))
        if lead_us > self._horizons[-1]:
            demand *= lead_us / self._horizons[-1]
            reason = "forecast-extended"
        if not isfinite(demand) or demand < 0:
            return None, "fallback-invalid"
        self._last_good[name] = tick
        return demand, reason
