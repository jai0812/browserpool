"""Fair ways to state which policy did better."""

import json
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import log
from typing import Protocol

CONVENTIONAL = ("fixed", "reactive", "target_tracking", "scheduled")
PREDICTIVE = ("predictive_point", "predictive_quantile")


class Result(Protocol):
    """The parts of a replay row used here."""

    @property
    def scenario(self) -> str: ...
    @property
    def seed(self) -> int: ...
    @property
    def policy(self) -> str: ...
    @property
    def settings(self) -> str: ...
    @property
    def eligible_1s(self) -> int: ...
    @property
    def ready_within_1s(self) -> int: ...
    @property
    def cost_usd(self) -> float: ...


def by_family(row: Result) -> str:
    """The policy, and its model if it has one."""
    model = json.loads(row.settings).get("model")
    return f"{row.policy}/{model}" if model else row.policy


def cost_at(points: Sequence[tuple[float, float]], level: float) -> float | None:
    """Interpolate the cost of serving exactly `level` from (cost, share) pairs.

    Only options that serve more than every cheaper one count. The logarithm of the share
    missed falls roughly in line with cost, so interpolation uses it. None means that the
    level lies outside the options tried.
    """
    best: list[tuple[float, float]] = []
    for cost, share in sorted(points):
        if best and share <= best[-1][1]:
            continue
        if best and best[-1][1] < level <= share:
            start, end, goal = (log(max(1 - s, 1e-6)) for s in (best[-1][1], share, level))
            return best[-1][0] + (cost - best[-1][0]) * (start - goal) / (start - end)
        best.append((cost, share))
    return None


def equal_service(
    rows: Sequence[Result], level: float, group: Callable[[Result], str] = by_family
) -> dict[tuple[str, str], float | None]:
    """Cost above cold start at the same service level, by scenario and policy family."""
    cold: dict[str, float] = defaultdict(float)
    totals: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(
        lambda: defaultdict(lambda: [0.0, 0.0, 0.0])
    )
    for row in rows:
        if row.policy == "cold":
            cold[row.scenario] += row.cost_usd
            continue
        total = totals[row.scenario, group(row)][row.settings]
        for i, value in enumerate((row.cost_usd, row.ready_within_1s, row.eligible_1s)):
            total[i] += value
    return {
        key: cost_at([(c - cold[key[0]], r / e) for c, r, e in options.values()], level)
        for key, options in totals.items()
    }


@dataclass(frozen=True, slots=True)
class HeadToHead:
    """One conventional and one predictive policy, both picked before these seeds were seen."""

    scenario: str
    conventional: str
    predictive: str
    conventional_share: float
    predictive_share: float
    conventional_cost: float
    predictive_cost: float
    cold_cost: float
    seed_changes: tuple[float, ...]
    """Relative change in cost above cold start, seed by seed."""

    @property
    def change(self) -> float:
        return (self.predictive_cost - self.conventional_cost) / (
            self.conventional_cost - self.cold_cost
        )

    @property
    def total_change(self) -> float:
        return self.predictive_cost / self.conventional_cost - 1


def head_to_head(
    rows: Sequence[Result], scenario: str, conventional: str, predictive: str
) -> HeadToHead:
    cost: dict[str, dict[int, float]] = defaultdict(dict)
    served: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for row in rows:
        if row.scenario == scenario:
            cost[row.policy][row.seed] = row.cost_usd
            served[row.policy][0] += row.ready_within_1s
            served[row.policy][1] += row.eligible_1s
    first, second, cold = cost[conventional], cost[predictive], cost["cold"]
    return HeadToHead(
        scenario=scenario,
        conventional=conventional,
        predictive=predictive,
        conventional_share=served[conventional][0] / served[conventional][1],
        predictive_share=served[predictive][0] / served[predictive][1],
        conventional_cost=sum(first.values()),
        predictive_cost=sum(second.values()),
        cold_cost=sum(cold.values()),
        seed_changes=tuple((second[s] - first[s]) / (first[s] - cold[s]) for s in sorted(first)),
    )
