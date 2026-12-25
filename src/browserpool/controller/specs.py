"""Named, validated policy settings, and how to build a policy from them."""

from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, field_validator

from browserpool.config import Config, NonNegative, Positive, Probability, to_us
from browserpool.controller.baselines import (
    FixedPolicy,
    ReactivePolicy,
    ScheduledPolicy,
    TargetTrackingPolicy,
)
from browserpool.controller.calendar import DemandHistory
from browserpool.controller.cold import ColdStartPolicy
from browserpool.controller.forecast import ForecastTape
from browserpool.controller.pool import PoolSettings
from browserpool.controller.predictive import PointDemand, PredictivePolicy, QuantileDemand
from browserpool.schemas import Policy

Count = Annotated[int, Field(ge=0)]


class ColdSpec(Config):
    kind: Literal["cold"] = "cold"


class FixedSpec(Config):
    kind: Literal["fixed"] = "fixed"
    target: Count


class ReactiveSpec(Config):
    kind: Literal["reactive"] = "reactive"
    low_ready: Annotated[float, Field(gt=0, lt=1)]
    grow: Annotated[float, Field(gt=1)]
    calm_s: Positive


class TargetTrackingSpec(Config):
    kind: Literal["target_tracking"] = "target_tracking"
    half_life_s: Positive
    safety: NonNegative
    buffer: Count = 1


class ScheduledSpec(Config):
    kind: Literal["scheduled"] = "scheduled"
    quantile: Probability
    scale: Positive = 1.0
    buffer: Count = 0


Model = Literal[
    "constant",
    "persistence",
    "seasonal_naive",
    "ewma",
    "poisson_linear",
    "tree_poisson",
    "tree_quantile",
]


class _Predictive(Config):
    model: Model
    refit: Literal["daily", "never"] = "daily"
    guard: bool = True
    """Hand over to target tracking while the model does worse than a moving average."""
    buffer: Count = 0


class PointSpec(_Predictive):
    """P5: expected demand from a model, plus a reserve."""

    kind: Literal["predictive_point"] = "predictive_point"
    safety: NonNegative

    @field_validator("model")
    @classmethod
    def _has_mean(cls, value: str) -> str:
        if value == "tree_quantile":
            raise ValueError("tree_quantile predicts no mean; use predictive_quantile")
        return value


class QuantileSpec(_Predictive):
    """P6: a high quantile of demand from a model."""

    kind: Literal["predictive_quantile"] = "predictive_quantile"
    level: Annotated[float, Field(ge=0.5, lt=1)]


class TrueRateSpec(Config):
    """P9: like P5, but given the hidden true arrival rate. It cannot be deployed."""

    kind: Literal["true_rate"] = "true_rate"
    safety: NonNegative
    buffer: Count = 0


ForecastSpec = PointSpec | QuantileSpec | TrueRateSpec

PolicySpec = Annotated[
    ColdSpec
    | FixedSpec
    | ReactiveSpec
    | TargetTrackingSpec
    | ScheduledSpec
    | PointSpec
    | QuantileSpec
    | TrueRateSpec,
    Field(discriminator="kind"),
]
POLICY_SPEC: TypeAdapter[PolicySpec] = TypeAdapter(PolicySpec)


def build_policy(
    spec: PolicySpec,
    interval_s: float,
    history: DemandHistory | None,
    tape: ForecastTape | None = None,
    slow_boot_s: float = 8.0,
) -> Policy:
    settings = PoolSettings(interval_us=to_us(interval_s), bootstrap_boot_us=to_us(slow_boot_s))
    if isinstance(spec, ForecastSpec):
        if tape is None:
            raise ValueError(f"{spec.kind} needs a forecast")
        if tape.interval_us != settings.interval_us:
            raise ValueError("the forecast interval differs from the decision interval")
    match spec:
        case ColdSpec():
            return ColdStartPolicy()
        case FixedSpec():
            return FixedPolicy(settings, spec.target)
        case ReactiveSpec():
            return ReactivePolicy(settings, spec.low_ready, spec.grow, spec.calm_s)
        case TargetTrackingSpec():
            return TargetTrackingPolicy(settings, spec.half_life_s, spec.safety, spec.buffer)
        case ScheduledSpec():
            if history is None:
                raise ValueError("the scheduled policy needs demand history from training days")
            return ScheduledPolicy(settings, history, spec.quantile, spec.scale, spec.buffer)
        case PointSpec():
            demand = PointDemand(spec.safety, spec.buffer)
            return PredictivePolicy(settings, tape, demand, spec.guard)
        case QuantileSpec():
            return PredictivePolicy(
                settings, tape, QuantileDemand(spec.level, spec.buffer), spec.guard
            )
        case TrueRateSpec():
            demand = PointDemand(spec.safety, spec.buffer)
            return PredictivePolicy(settings, tape, demand, guard=False)
