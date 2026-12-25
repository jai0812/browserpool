"""Binned arrival counts as an observer would see them."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from browserpool.config import Telemetry, to_us
from browserpool.schemas import Int64Array


@dataclass(frozen=True, slots=True)
class ArrivalBins:
    """Counts for half-open bins `[i * bin_us, (i + 1) * bin_us)`.

    A count of zero with `observed` true means no demand. When `observed` is false the count
    is unknown, and its stored zero must not be read as demand.
    """

    bin_us: int
    counts: Int64Array
    observed: NDArray[np.bool_]
    available_at_us: Int64Array


def bin_arrivals(
    arrival_us: Int64Array, horizon_us: int, bin_us: int, telemetry: Telemetry
) -> ArrivalBins:
    """Count arrivals per complete bin. A bin that touches a telemetry gap is unobserved."""
    bins = horizon_us // bin_us
    index = arrival_us // bin_us
    counts = np.bincount(index[index < bins], minlength=bins).astype(np.int64)
    starts = np.arange(bins, dtype=np.int64) * bin_us
    ends = starts + bin_us
    observed = np.ones(bins, dtype=np.bool_)
    for gap in telemetry.gaps:
        observed &= (ends <= to_us(gap.start_s)) | (starts >= to_us(gap.end_s))
    counts[~observed] = 0
    return ArrivalBins(bin_us, counts, observed, ends + to_us(telemetry.delay_s))
