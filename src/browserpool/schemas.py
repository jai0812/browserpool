"""Contracts shared by the components.

`Trace` holds hidden facts such as how long each session will last. Policies never receive
it; they receive an `Observation`, which contains only what an operator could see.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

Int64Array = NDArray[np.int64]
Int8Array = NDArray[np.int8]

NEVER = -1
"""Marks an absent time or identifier in integer arrays."""


class Disposition(IntEnum):
    """How a request's wait for a browser ended."""

    PENDING = 0
    READY = 1
    REJECTED = 2
    CANCELED = 3
    TIMEOUT = 4
    CENSORED = 5


class SessionOutcome(IntEnum):
    """How a session that became ready ended."""

    NONE = 0
    COMPLETED = 1
    EXPIRED = 2
    CANCELED = 3
    FAILED = 4
    CENSORED = 5


class InstanceState(IntEnum):
    PROVISIONING = 0
    READY = 1
    BUSY = 2
    TERMINATING = 3
    TERMINATED = 4


@dataclass(frozen=True, slots=True)
class Trace:
    """Offered requests in arrival order. All times are microseconds.

    `deadline_us`, `cancel_us` and `timeout_us` are durations: the first two run from arrival
    and the last from readiness. `cancel_us` is NEVER when the client does not cancel.
    """

    scenario_id: str
    seed: int
    start: datetime
    horizon_us: int
    profiles: tuple[str, ...]
    tenants: tuple[str, ...]
    arrival_us: Int64Array
    dwell_us: Int64Array
    deadline_us: Int64Array
    cancel_us: Int64Array
    timeout_us: Int64Array
    profile: Int8Array
    tenant: Int8Array

    def __len__(self) -> int:
        return len(self.arrival_us)


@dataclass(frozen=True, slots=True)
class ProfileObservation:
    """What the controller can see about one browser profile at decision time.

    `arrivals_since_last` is None when that count is missing or has not been reported yet.
    """

    ready: int
    busy: int
    terminating: int
    queued: int
    boot_ages_us: tuple[int, ...]
    arrivals_since_last: int | None
    boots_completed_us: tuple[int, ...]
    boot_failures_since_last: int
    free_slots: int


@dataclass(frozen=True, slots=True)
class Observation:
    now_us: int
    launch_budget: int
    profiles: Mapping[str, ProfileObservation]


@dataclass(frozen=True, slots=True)
class Decision:
    """Requested changes for one profile. The engine applies the limits."""

    launch: int = 0
    retire: int = 0
    reason: str = "hold"


class Policy(Protocol):
    def decide(self, observation: Observation) -> Mapping[str, Decision]:
        """Return requested changes. Profiles left out are unchanged."""
        ...
