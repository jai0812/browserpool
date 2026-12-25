"""Request-level service metrics and costs.

A service target needs a denominator that no policy can change. A slow policy gives clients
more time to cancel, so leaving out everyone who canceled would flatter it. Here a request is
eligible for a target only if its client was willing to wait that long. That depends on the
trace alone. Rejections and timeouts always count as misses.
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from browserpool.config import SimulatorConfig
from browserpool.schemas import NEVER, Disposition, InstanceState, Int64Array, SessionOutcome, Trace
from browserpool.simulator.engine import RunResult

FAST_US = 1_000_000


@dataclass(frozen=True, slots=True)
class Summary:
    offered: int
    dispositions: dict[str, int]
    outcomes: dict[str, int]
    eligible_1s: int
    ready_within_1s: int
    eligible_deadline: int
    ready_by_deadline: int
    warm_hits: int
    ready_latency_s: dict[str, float] | None
    state_seconds: dict[str, float]
    launches: int
    cost_usd: dict[str, float]
    drain_cost_usd: float
    total_cost_usd: float

    @property
    def share_within_1s(self) -> float | None:
        return _ratio(self.ready_within_1s, self.eligible_1s)

    @property
    def share_by_deadline(self) -> float | None:
        return _ratio(self.ready_by_deadline, self.eligible_deadline)

    @property
    def warm_hit_share(self) -> float | None:
        """Warm assignments among requests eligible for the 1-second target."""
        return _ratio(self.warm_hits, self.eligible_1s)

    @property
    def cost_per_ready_usd(self) -> float | None:
        return _ratio(self.total_cost_usd, self.dispositions["ready"])


def _ratio(numerator: float, denominator: float) -> float | None:
    return numerator / denominator if denominator else None


def ready_latency_us(trace: Trace, result: RunResult) -> Int64Array:
    """Arrival-to-ready time for the requests that became ready."""
    ready = result.disposition == Disposition.READY
    latency: Int64Array = result.ready_us[ready] - trace.arrival_us[ready]
    return latency


def pooled_quantiles_s(
    latencies_us: Sequence[Int64Array], quantiles: Sequence[float]
) -> list[float] | None:
    """Quantiles over all requests together, not an average of each run's quantiles."""
    pooled = np.concatenate(latencies_us) if latencies_us else np.empty(0)
    if len(pooled) == 0:
        return None
    return [float(q) for q in np.quantile(pooled, quantiles) / 1e6]


def summarize(trace: Trace, result: RunResult, config: SimulatorConfig) -> Summary:
    latency = np.where(
        result.disposition == Disposition.READY, result.ready_us - trace.arrival_us, NEVER
    )
    ready: NDArray[np.bool_] = latency != NEVER
    patient = trace.cancel_us == NEVER
    eligible_1s = patient | (trace.cancel_us > FAST_US)
    eligible_deadline = patient | (trace.cancel_us >= trace.deadline_us)
    quantiles = pooled_quantiles_s([latency[ready]], (0.5, 0.95, 0.99))

    profiles = list(config.profiles.values())
    total = result.total.cost_usd(config.costs, profiles)
    drain = (result.total - result.before_horizon).cost_usd(config.costs, profiles)
    return Summary(
        offered=len(trace),
        dispositions={
            d.name.lower(): int(np.sum(result.disposition == d))
            for d in Disposition
            if d != Disposition.PENDING
        },
        outcomes={
            o.name.lower(): int(np.sum(result.outcome == o))
            for o in SessionOutcome
            if o != SessionOutcome.NONE
        },
        eligible_1s=int(eligible_1s.sum()),
        ready_within_1s=int(np.sum(eligible_1s & ready & (latency <= FAST_US))),
        eligible_deadline=int(eligible_deadline.sum()),
        ready_by_deadline=int(np.sum(eligible_deadline & ready & (latency < trace.deadline_us))),
        warm_hits=int(np.sum(eligible_1s & (result.warm_hit == 1))),
        ready_latency_s=None
        if quantiles is None
        else dict(zip(("p50", "p95", "p99"), quantiles, strict=True)),
        state_seconds={
            s.name.lower(): result.total.seconds(s)
            for s in InstanceState
            if s != InstanceState.TERMINATED
        },
        launches=sum(result.total.launches),
        cost_usd=total,
        drain_cost_usd=sum(drain.values()),
        total_cost_usd=sum(total.values()),
    )
