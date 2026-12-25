"""Local-time slots, and the demand history available before a replay starts."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import numpy as np
from numpy.typing import NDArray

from browserpool.schemas import Int64Array

SLOT_S = 300


@dataclass(frozen=True, slots=True)
class DemandHistory:
    """Observed arrivals per bin and profile, all from before `replay_start`."""

    start: datetime
    replay_start: datetime
    timezone: str
    bin_us: int
    counts: dict[str, Int64Array]
    observed: NDArray[np.bool_]

    def __post_init__(self) -> None:
        end = self.start + timedelta(microseconds=self.bin_us * len(self.observed))
        if end > self.replay_start:
            raise ValueError("demand history must end before the replay starts")


@lru_cache(maxsize=8)
def _zone(name: str) -> ZoneInfo:
    return ZoneInfo(name)


def slot_at(start: datetime, timezone: str, now_us: int) -> tuple[int, int]:
    """Return (1 if weekend else 0, slot of the local day)."""
    local = (start + timedelta(microseconds=now_us)).astimezone(_zone(timezone))
    return int(local.weekday() >= 5), (local.hour * 3600 + local.minute * 60) // SLOT_S


def local_slots(
    start: datetime, timezone: str, bins: int, bin_us: int
) -> tuple[Int64Array, Int64Array, Int64Array]:
    """Return weekend flag, slot and day number for the start of each bin."""
    per_slot = SLOT_S * 1_000_000 // bin_us
    if per_slot * bin_us != SLOT_S * 1_000_000:
        raise ValueError("the bin must divide a slot exactly")
    zone = _zone(timezone)
    first = start.astimezone(zone).date()
    rows = []
    for index in range(0, bins, per_slot):
        local = (start + timedelta(microseconds=index * bin_us)).astimezone(zone)
        slot = (local.hour * 3600 + local.minute * 60) // SLOT_S
        rows.append((int(local.weekday() >= 5), slot, (local.date() - first).days))
    table = np.repeat(np.array(rows, dtype=np.int64), per_slot, axis=0)[:bins]
    return table[:, 0], table[:, 1], table[:, 2]
