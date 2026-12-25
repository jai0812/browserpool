"""Demand forecasts for a whole replay, as a policy receives them.

Clients arrive regardless of the policy, so forecasts can be prepared once per trace and read
by any policy (ADR-003). Row `k` was made at tick `k` from counts published by then.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, fields

import numpy as np
from numpy.typing import NDArray

Floats = NDArray[np.float64]
Bools = NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class ProfileForecast:
    mean: Floats
    """Expected arrivals, by tick and horizon."""
    quantiles: Floats
    """Quantiles of the smoothed count, by tick, horizon and level."""
    fresh: Bools
    """False when the newest count that should have been published is missing."""
    drifted: Bools
    """True while the model has recently done worse than a moving average."""


@dataclass(frozen=True, slots=True)
class ForecastTape:
    interval_us: int
    horizons_us: tuple[int, ...]
    levels: tuple[float, ...]
    profiles: Mapping[str, ProfileForecast]

    def checksum(self) -> str:
        digest = hashlib.sha256(repr((self.interval_us, self.horizons_us, self.levels)).encode())
        for name in sorted(self.profiles):
            digest.update(name.encode())
            for field in fields(ProfileForecast):
                digest.update(getattr(self.profiles[name], field.name).tobytes())
        return digest.hexdigest()
