"""Typed, validated configuration. Seconds here; integer microseconds inside the engine."""

from datetime import UTC, datetime
from itertools import pairwise
from math import exp, log
from pathlib import Path
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo

import numpy as np
import yaml
from numpy.typing import NDArray
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

US = 1_000_000
Z95 = 1.6448536269514722

NonNegative = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Probability = Annotated[float, Field(ge=0, le=1)]


def to_us(seconds: float) -> int:
    """Convert seconds to the nearest whole microsecond."""
    return round(seconds * US)


class Config(BaseModel):
    """Base for immutable configuration that rejects unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


# --- distributions ---------------------------------------------------------------------------


class Constant(Config):
    kind: Literal["constant"] = "constant"
    value_s: NonNegative

    def sample_us(self, rng: np.random.Generator, size: int) -> NDArray[np.int64]:
        return np.full(size, to_us(self.value_s), dtype=np.int64)


class Uniform(Config):
    kind: Literal["uniform"] = "uniform"
    low_s: NonNegative
    high_s: NonNegative

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.high_s < self.low_s:
            raise ValueError("high_s must be at least low_s")
        return self

    def sample_us(self, rng: np.random.Generator, size: int) -> NDArray[np.int64]:
        return np.rint(rng.uniform(self.low_s, self.high_s, size) * US).astype(np.int64)


class Exponential(Config):
    kind: Literal["exponential"] = "exponential"
    mean_s: Positive

    def sample_us(self, rng: np.random.Generator, size: int) -> NDArray[np.int64]:
        return np.rint(rng.exponential(self.mean_s, size) * US).astype(np.int64)


class LogNormal(Config):
    kind: Literal["lognormal"] = "lognormal"
    median_s: Positive
    p95_s: Positive
    max_s: Positive | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.p95_s <= self.median_s:
            raise ValueError("p95_s must exceed median_s")
        return self

    @property
    def sigma(self) -> float:
        return log(self.p95_s / self.median_s) / Z95

    @property
    def untruncated_mean_s(self) -> float:
        return self.median_s * exp(self.sigma**2 / 2)

    def sample_us(self, rng: np.random.Generator, size: int) -> NDArray[np.int64]:
        values = rng.lognormal(log(self.median_s), self.sigma, size)
        if self.max_s is not None:
            values = np.minimum(values, self.max_s)
        return np.rint(values * US).astype(np.int64)


Distribution = Annotated[Constant | Uniform | Exponential | LogNormal, Field(discriminator="kind")]

# --- demand ----------------------------------------------------------------------------------


class RateStep(Config):
    at_day: NonNegative
    factor: NonNegative


class Bursts(Config):
    """Two-state Markov-modulated rate: calm (factor 1) and burst."""

    factor: Positive
    mean_calm_s: Positive
    mean_burst_s: Positive


class Pulses(Config):
    """Unannounced short surges at random times."""

    per_day: Positive
    factor: Positive
    duration_s: Positive


class Batch(Config):
    """A job that submits many requests at a known local time."""

    hour: Annotated[int, Field(ge=0, le=23)]
    minute: Annotated[int, Field(ge=0, le=59)] = 0
    weekdays: tuple[Annotated[int, Field(ge=0, le=6)], ...] = (0, 1, 2, 3, 4)
    size: Annotated[int, Field(gt=0)]
    spread_s: Positive = 5.0


class QuietHours(Config):
    """Local hours with no organic demand, from start up to but excluding end."""

    start_hour: Annotated[int, Field(ge=0, le=23)]
    end_hour: Annotated[int, Field(ge=1, le=24)]


class Arrivals(Config):
    base_rate_per_s: NonNegative
    rate_bin_s: Positive = 5.0
    timezone: str = "America/New_York"
    daily_amplitude: Probability = 0.0
    peak_hour: Annotated[float, Field(ge=0, lt=24)] = 14.0
    weekend_factor: NonNegative = 1.0
    overdispersion_shape: Positive | None = None
    overdispersion_block_s: Positive = 60.0
    step: RateStep | None = None
    bursts: Bursts | None = None
    pulses: Pulses | None = None
    batches: tuple[Batch, ...] = ()
    quiet_hours: QuietHours | None = None

    @field_validator("timezone")
    @classmethod
    def _known_zone(cls, value: str) -> str:
        ZoneInfo(value)
        return value


class DwellShift(Config):
    at_day: NonNegative
    long_share: Probability


class Dwell(Config):
    """Mixture of short and long sessions."""

    short: LogNormal = LogNormal(median_s=60, p95_s=240, max_s=1800)
    long: LogNormal = LogNormal(median_s=400, p95_s=1500, max_s=3600)
    long_share: Probability = 0.1
    shift: DwellShift | None = None


class Cancellation(Config):
    probability: Probability = 0.02
    after: Distribution = Exponential(mean_s=60)


class TraceConfig(Config):
    start: AwareDatetime = datetime(2026, 2, 2, tzinfo=UTC)
    horizon_days: Positive = 56
    arrivals: Arrivals
    dwell: Dwell = Dwell()
    cancellation: Cancellation = Cancellation()
    deadline_s: Positive = 10.0
    requested_timeouts_s: tuple[Positive, ...] = (600.0, 1800.0)
    profile_shares: dict[str, Positive] = Field(default={"standard": 1.0}, min_length=1)
    tenant_shares: dict[str, Positive] = Field(
        default={"small": 0.5, "medium": 0.3, "large": 0.2}, min_length=1
    )


# --- simulated platform ----------------------------------------------------------------------


class Profile(Config):
    cpu_millicores: Annotated[int, Field(gt=0)] = 1000
    memory_mb: Annotated[int, Field(gt=0)] = 1024
    price_factor: Positive = 1.0
    boot: Distribution = LogNormal(median_s=2, p95_s=8, max_s=60)
    teardown: Distribution = LogNormal(median_s=0.5, p95_s=1.5, max_s=30)
    boot_failure_probability: Probability = 0.005
    min_warm: Annotated[int, Field(ge=0)] = 0
    max_warm: Annotated[int, Field(ge=0)] = 500

    @model_validator(mode="after")
    def _warm_bounds(self) -> Self:
        if self.min_warm > self.max_warm:
            raise ValueError("min_warm must not exceed max_warm")
        return self


class Incident(Config):
    """A period when boots are slower or fail more often."""

    start_s: NonNegative
    end_s: Positive
    boot_time_factor: Positive = 1.0
    boot_failure_probability: Probability | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Self:
        if self.end_s <= self.start_s:
            raise ValueError("end_s must be after start_s")
        return self


class HostFault(Config):
    """A host that stops, killing its browsers, then returns."""

    at_s: NonNegative
    host: Annotated[int, Field(ge=0)]
    down_s: Positive


class Costs(Config):
    """Hypothetical prices. These are assumptions, not any provider's real costs."""

    provisioning_usd_per_hour: NonNegative = 0.04
    ready_usd_per_hour: NonNegative = 0.04
    busy_usd_per_hour: NonNegative = 0.04
    terminating_usd_per_hour: NonNegative = 0.04
    usd_per_launch: NonNegative = 0.001


class SimulatorConfig(Config):
    profiles: dict[str, Profile] = Field(default={"standard": Profile()}, min_length=1)
    hosts: Annotated[int, Field(gt=0)] = 10
    host_cpu_millicores: Annotated[int, Field(gt=0)] = 32_000
    host_memory_mb: Annotated[int, Field(gt=0)] = 65_536
    max_instances: Annotated[int, Field(gt=0)] = 300
    max_queue: Annotated[int, Field(ge=0)] = 1000
    decision_interval_s: Positive = 15.0
    launches_per_interval: Annotated[int, Field(ge=0)] = 100
    max_emergency_boots: Annotated[int, Field(ge=0)] = 100
    idle_ttl_s: Positive | None = 600.0
    max_session_s: Positive = 1800.0
    dispatch: Distribution = Uniform(low_s=0.05, high_s=0.3)
    failures_before_backoff: Annotated[int, Field(gt=0)] = 3
    backoff_base_s: Positive = 1.0
    backoff_max_s: Positive = 30.0
    drain_s: NonNegative = 3600.0
    incidents: tuple[Incident, ...] = ()
    host_faults: tuple[HostFault, ...] = ()
    costs: Costs = Costs()

    @model_validator(mode="after")
    def _hosts_exist(self) -> Self:
        for fault in self.host_faults:
            if fault.host >= self.hosts:
                raise ValueError(f"host fault refers to host {fault.host}, of {self.hosts}")
        ordered = sorted(self.incidents, key=lambda i: i.start_s)
        for first, second in pairwise(ordered):
            if second.start_s < first.end_s:
                raise ValueError("incidents must not overlap")
        return self


class TelemetryGap(Config):
    start_s: NonNegative
    end_s: Positive


class Telemetry(Config):
    """Defects in what an observer sees. They never change the demand itself."""

    delay_s: NonNegative = 0.0
    gaps: tuple[TelemetryGap, ...] = ()


class Scenario(Config):
    scenario_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]*$")]
    description: str
    trace: TraceConfig
    simulator: SimulatorConfig = SimulatorConfig()
    telemetry: Telemetry = Telemetry()

    @model_validator(mode="after")
    def _profiles_match(self) -> Self:
        unknown = set(self.trace.profile_shares) - set(self.simulator.profiles)
        if unknown:
            raise ValueError(f"trace uses profiles the simulator lacks: {sorted(unknown)}")
        return self


def load_scenario(path: Path) -> Scenario:
    """Read and validate a scenario file."""
    return Scenario.model_validate(yaml.safe_load(path.read_text()))
