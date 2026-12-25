"""Exact capacity-time accounting.

Time in a state is the sum of exit times minus the sum of entry times. With integer times
this is exact, however many events there are.
"""

from dataclasses import dataclass

from browserpool.config import Costs, Profile
from browserpool.schemas import InstanceState

RESIDENT = (
    InstanceState.PROVISIONING,
    InstanceState.READY,
    InstanceState.BUSY,
    InstanceState.TERMINATING,
)
_HOUR_US = 3_600_000_000


@dataclass(frozen=True, slots=True)
class Usage:
    """Instance-microseconds per profile and resident state, and launches per profile."""

    state_us: tuple[tuple[int, ...], ...]
    launches: tuple[int, ...]

    def __sub__(self, other: "Usage") -> "Usage":
        return Usage(
            tuple(
                tuple(a - b for a, b in zip(mine, theirs, strict=True))
                for mine, theirs in zip(self.state_us, other.state_us, strict=True)
            ),
            tuple(a - b for a, b in zip(self.launches, other.launches, strict=True)),
        )

    def seconds(self, state: InstanceState) -> float:
        return sum(row[state] for row in self.state_us) / 1e6

    def cost_usd(self, costs: Costs, profiles: list[Profile]) -> dict[str, float]:
        """Split the cost by state, with launch fees separate."""
        rates = (
            costs.provisioning_usd_per_hour,
            costs.ready_usd_per_hour,
            costs.busy_usd_per_hour,
            costs.terminating_usd_per_hour,
        )
        result = {
            state.name.lower(): sum(
                row[state] * profile.price_factor
                for row, profile in zip(self.state_us, profiles, strict=True)
            )
            * rates[state]
            / _HOUR_US
            for state in RESIDENT
        }
        result["launches"] = sum(self.launches) * costs.usd_per_launch
        return result


class Ledger:
    """Counts instances per profile and state, and integrates those counts over time."""

    def __init__(self, profiles: int) -> None:
        self.counts = [[0, 0, 0, 0] for _ in range(profiles)]
        self.launches = [0] * profiles
        self.resident = 0
        self.peak_resident = 0
        self._time = [[0, 0, 0, 0] for _ in range(profiles)]

    def enter(self, profile: int, state: int, now_us: int) -> None:
        self.counts[profile][state] += 1
        self._time[profile][state] -= now_us

    def leave(self, profile: int, state: int, now_us: int) -> None:
        self.counts[profile][state] -= 1
        self._time[profile][state] += now_us

    def usage(self, now_us: int) -> Usage:
        """Return totals up to now, including instances that are still resident."""
        return Usage(
            tuple(
                tuple(t + n * now_us for t, n in zip(times, counts, strict=True))
                for times, counts in zip(self._time, self.counts, strict=True)
            ),
            tuple(self.launches),
        )
