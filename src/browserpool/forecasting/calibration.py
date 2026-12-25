"""M6: shift quantiles so that recent forecasts would have had the right coverage.

Demand is autocorrelated, so this comes with no guarantee. Coverage must be measured on later
data and reported.
"""

from dataclasses import dataclass

import numpy as np

from browserpool.forecasting.features import Floats
from browserpool.forecasting.models import QUANTILES


@dataclass(frozen=True, slots=True)
class Calibration:
    shifts: tuple[float, ...]
    """One per quantile, in units of the square root of the predicted level."""

    @classmethod
    def fit(cls, smoothed: Floats, actual: Floats) -> "Calibration":
        """`actual` is the count plus the same noise used in training."""
        error = (actual[:, None] - smoothed) / _scale(smoothed)
        return cls(tuple(float(np.quantile(error[:, i], q)) for i, q in enumerate(QUANTILES)))

    def apply(self, smoothed: Floats) -> Floats:
        return np.sort(smoothed + np.array(self.shifts) * _scale(smoothed), axis=1)


def _scale(smoothed: Floats) -> Floats:
    scale: Floats = np.sqrt(np.maximum(smoothed, 0) + 1)
    return scale
