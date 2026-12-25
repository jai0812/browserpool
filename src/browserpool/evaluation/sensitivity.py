"""Repeat the main comparison under other assumptions, one change at a time.

Every policy is retuned for every condition. Other prices need no replay: no policy sees
prices, so costs follow exactly from the recorded hours and launches.
"""

import hashlib
import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from math import ceil
from pathlib import Path
from typing import Annotated

import yaml
from pydantic import Field

from browserpool.config import Config, Costs, LogNormal, NonNegative, Positive, Scenario
from browserpool.config import load_scenario as load
from browserpool.controller.specs import ForecastSpec, PolicySpec
from browserpool.evaluation.compare import (
    Comparison,
    Pooled,
    Portion,
    Row,
    Targets,
    check_fairness,
    choose,
    pool,
    prepare_tapes,
    run_all,
    write_rows,
)
from browserpool.evaluation.files import source_hash, write_json
from browserpool.evaluation.final import (
    FinalPlan,
    FrozenPolicies,
    Outcome,
    Picks,
    interval_text,
    judge,
    pick_pair,
    reserve_settings,
)
from browserpool.evaluation.runs import RunRequest
from browserpool.evaluation.splits import Splits, load_yaml
from browserpool.evaluation.summary import CONVENTIONAL, PREDICTIVE
from browserpool.evaluation.tapes import request_for

POLICIES = ("cold", *CONVENTIONAL, *PREDICTIVE)
RESERVE = {
    "fixed": "target",
    "target_tracking": "safety",
    "scheduled": "scale",
    "predictive_point": "safety",
    "predictive_quantile": "level",
}
COLD_SERVES = 0.95
"""Below this share by the deadline, cold start skips so many sessions that it is a poor
reference: both policies then carry session costs that it avoids, which hides savings."""
Name = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]*$")]


class Condition(Config):
    """Factors on the usual assumptions."""

    name: Name
    boot: Positive = 1.0
    sessions: Positive = 1.0
    traffic: Positive = 1.0


class Prices(Config):
    """Factors on the price of an idle hour and on the fee per launch."""

    name: Name
    idle: NonNegative = 1.0
    launch: NonNegative = 1.0


class SensitivityPlan(Config):
    plan_id: Name
    splits: str
    forecast_settings: str
    final_plan: str
    comparison: str
    scenarios: Annotated[tuple[str, ...], Field(min_length=1)]
    tune: Portion
    evaluate: Portion
    conditions: Annotated[tuple[Condition, ...], Field(min_length=1)]
    prices: tuple[Prices, ...] = ()


def _stretch(times: LogNormal, factor: float) -> LogNormal:
    longest = None if times.max_s is None else times.max_s * factor
    return LogNormal(median_s=times.median_s * factor, p95_s=times.p95_s * factor, max_s=longest)


def change(scenario: Scenario, condition: Condition) -> Scenario:
    """Apply a condition. Fleet limits grow with the number of browsers that demand needs."""
    trace, machines = scenario.trace, scenario.simulator
    size = condition.traffic * condition.sessions

    def grow(count: int, factor: float = size) -> int:
        return ceil(count * factor)

    arrivals = trace.arrivals.model_copy(
        update={
            "base_rate_per_s": trace.arrivals.base_rate_per_s * condition.traffic,
            "batches": tuple(
                batch.model_copy(update={"size": max(1, round(batch.size * condition.traffic))})
                for batch in trace.arrivals.batches
            ),
        }
    )
    dwell = trace.dwell.model_copy(
        update={
            "short": _stretch(trace.dwell.short, condition.sessions),
            "long": _stretch(trace.dwell.long, condition.sessions),
        }
    )
    profiles = {}
    for name, profile in machines.profiles.items():
        if not isinstance(profile.boot, LogNormal):
            raise ValueError("boot times must be lognormal to be stretched")
        profiles[name] = profile.model_copy(
            update={
                "boot": _stretch(profile.boot, condition.boot),
                "max_warm": grow(profile.max_warm),
            }
        )
    changed = scenario.model_copy(
        update={
            "trace": trace.model_copy(
                update={
                    "arrivals": arrivals,
                    "dwell": dwell,
                    "requested_timeouts_s": tuple(
                        t * condition.sessions for t in trace.requested_timeouts_s
                    ),
                }
            ),
            "simulator": machines.model_copy(
                update={
                    "profiles": profiles,
                    "hosts": grow(machines.hosts),
                    "max_instances": grow(machines.max_instances),
                    "max_queue": grow(machines.max_queue, condition.traffic),
                    "launches_per_interval": grow(
                        machines.launches_per_interval, condition.traffic
                    ),
                    "max_emergency_boots": grow(machines.max_emergency_boots, condition.traffic),
                    "max_session_s": machines.max_session_s * condition.sessions,
                }
            ),
        }
    )
    return Scenario.model_validate(changed.model_dump())


def slow_boot_s(scenario: Scenario) -> float:
    """The slow-boot time that an operator would know from experience."""
    boots = [profile.boot for profile in scenario.simulator.profiles.values()]
    return max(boot.p95_s for boot in boots if isinstance(boot, LogNormal))


def reprice(row: Row, costs: Costs, prices: Prices) -> Row:
    """Work out what a replay would have cost at other prices."""
    idle = row.idle_seconds / 3600 * costs.ready_usd_per_hour * (prices.idle - 1)
    launches = row.launches * costs.usd_per_launch * (prices.launch - 1)
    return replace(row, cost_usd=row.cost_usd + idle + launches)


@dataclass(frozen=True, slots=True)
class Cell:
    """One scenario under one condition and one set of prices."""

    condition: str
    outcome: Outcome
    cold_by_deadline: float
    at_edge: tuple[str, ...]
    """Compared policies whose tuned reserve is the smallest or largest that was tried."""
    untuned: Outcome


def _tuned(rows: Sequence[Row], targets: Targets) -> Picks:
    options: dict[str, list[Pooled]] = defaultdict(list)
    for option in pool(rows):
        options[option.policy].append(option)
    return pick_pair({kind: choose(group, targets) for kind, group in options.items()}, targets)


def _at_edge(picks: Picks, grid: dict[str, list[PolicySpec]]) -> tuple[str, ...]:
    edges = []
    for kind in (picks.conventional, picks.predictive):
        if kind in RESERVE:
            tried = {getattr(spec, RESERVE[kind]) for spec in grid[kind]}
            if picks.policies[kind][RESERVE[kind]] in (min(tried), max(tried)):
                edges.append(kind)
    return tuple(edges)


def _wanted(
    final: FinalPlan, picks: Sequence[Picks], untuned: Picks
) -> list[tuple[str, PolicySpec]]:
    """Every replay needed to judge these picks, once each."""
    wanted: dict[str, PolicySpec] = {}
    for one in picks:
        specs = [one.spec(kind) for kind in ("cold", one.conventional, one.predictive)]
        for kind in dict.fromkeys((one.conventional, one.predictive)):
            if kind in final.ladders:
                specs += reserve_settings(final, one, kind)
        wanted |= {spec.model_dump_json(): spec for spec in specs}
    for kind in (untuned.conventional, untuned.predictive):
        spec = untuned.spec(kind)
        wanted[spec.model_dump_json()] = spec
    return list(wanted.items())


def _judged(
    final: FinalPlan, picks: Picks, found: dict[tuple[str, int], Row], seeds: Sequence[int]
) -> Outcome:
    rows = []
    for seed in seeds:
        for kind in ("cold", picks.conventional, picks.predictive):
            rows.append(replace(found[picks.spec(kind).model_dump_json(), seed], phase="frozen"))
        for kind in (picks.conventional, picks.predictive):
            for spec in reserve_settings(final, picks, kind) if kind in final.ladders else ():
                key = spec.model_dump_json(), seed
                if key in found:
                    rows.append(replace(found[key], phase="ladder"))
    return judge(final, picks, rows, rows[0].scenario)


def sensitivity(path: Path, output: Path, workers: int) -> Path:
    """Run a sensitivity plan on development data, write its results and return the folder."""
    plan = SensitivityPlan.model_validate(load_yaml(path))
    here = path.parent
    splits = Splits.model_validate(load_yaml(here / plan.splits))
    for portion in (plan.tune, plan.evaluate):
        splits.refuse_held_out(portion.seeds, portion.days)
    if set(plan.tune.seeds) & set(plan.evaluate.seeds):
        raise ValueError("tuning and evaluation must use different seeds")
    # With no primary scenarios, every interval has the plan's ordinary confidence.
    final = FinalPlan.model_validate(load_yaml(here / plan.final_plan)).model_copy(
        update={"primary": ()}
    )
    frozen = FrozenPolicies.model_validate(
        load_yaml((here / plan.final_plan).parent / final.policies)
    )
    comparison = Comparison.model_validate(load_yaml(here / plan.comparison))
    grid = {k: specs for k, specs in comparison.candidates().items() if k in POLICIES}
    settings = here / plan.forecast_settings
    tapes = output.parent / "tapes"

    digest = hashlib.sha256(
        json.dumps(
            {
                "plan": plan.model_dump(mode="json"),
                "final": final.model_dump(mode="json"),
                "frozen": frozen.model_dump(mode="json"),
                "grids": comparison.model_dump(mode="json"),
                "source": source_hash(),
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()[:12]
    folder = output / f"{plan.plan_id}-{digest}"
    places: dict[tuple[str, str], tuple[Path, float]] = {}
    costs: dict[str, Costs] = {}
    for name in plan.scenarios:
        usual = load(here / name)
        costs[usual.scenario_id] = usual.simulator.costs
        for condition in plan.conditions:
            scenario = change(usual, condition)
            place = folder / "scenarios" / condition.name / f"{Path(name).stem}.yaml"
            place.parent.mkdir(parents=True, exist_ok=True)
            place.write_text(yaml.safe_dump(scenario.model_dump(mode="json"), sort_keys=False))
            places[condition.name, usual.scenario_id] = place.resolve(), slow_boot_s(scenario)

    def job(
        part: str, key: tuple[str, str], seed: int, policy: PolicySpec
    ) -> tuple[str, RunRequest]:
        place, slow = places[key]
        days = (plan.tune if part == "tune" else plan.evaluate).days
        return f"{key[0]}/{part}", RunRequest(
            place, seed, days, splits.train_days, policy, settings, tapes, slow
        )

    prepare_tapes(
        {
            request_for(policy, place, seed, portion.days, settings)
            for place, _ in places.values()
            for portion in (plan.tune, plan.evaluate)
            for seed in portion.seeds
            for specs in grid.values()
            for policy in specs
            if isinstance(policy, ForecastSpec)
        },
        tapes,
        workers,
    )
    tuning = run_all(
        [
            job("tune", key, seed, policy)
            for key in places
            for seed in plan.tune.seeds
            for specs in grid.values()
            for policy in specs
        ],
        workers,
    )
    write_rows(folder / "tuning.csv", tuning)

    # Pick settings on the tuning seeds alone: one choice per condition, and one per price set.
    first = plan.conditions[0].name
    cases = [(c.name, Prices(name="usual")) for c in plan.conditions]
    cases += [(first, prices) for prices in plan.prices]
    picks = {
        (condition, prices.name, scenario): _tuned(
            [
                reprice(row, costs[scenario], prices)
                for row in tuning
                if row.phase == f"{condition}/tune" and row.scenario == scenario
            ],
            final.targets,
        )
        for condition, prices in cases
        for scenario in costs
    }
    asked: list[tuple[tuple[str, str], str, int, PolicySpec]] = []
    for key in places:
        mine = [p for (c, _, s), p in picks.items() if (c, s) == key]
        for text, policy in _wanted(final, mine, frozen.scenarios[key[1]]):
            asked += [(key, text, seed, policy) for seed in plan.evaluate.seeds]
    asked.sort(key=lambda a: (a[0], a[2]))  # Keep each trace's replays together.
    evaluation = run_all([job("evaluate", k, seed, p) for k, _, seed, p in asked], workers)
    rows = tuning + evaluation
    check_fairness(rows)
    write_rows(folder / "results.csv", rows)

    found: dict[tuple[str, str], dict[tuple[str, int], Row]] = defaultdict(dict)
    for (key, text, seed, _), row in zip(asked, evaluation, strict=True):
        found[key][text, seed] = row
    cells: list[Cell] = []
    for label, prices in cases:
        for scenario_id, usual_costs in costs.items():
            here_rows = {
                k: reprice(row, usual_costs, prices) for k, row in found[label, scenario_id].items()
            }
            chosen = picks[label, prices.name, scenario_id]
            cold = pool([r for r in here_rows.values() if r.policy == "cold"])[0]
            name = label if prices.name == "usual" else prices.name
            cells.append(
                Cell(
                    name,
                    _judged(final, chosen, here_rows, plan.evaluate.seeds),
                    cold.share_by_deadline,
                    _at_edge(chosen, grid),
                    _judged(final, _as_frozen(frozen, scenario_id), here_rows, plan.evaluate.seeds),
                )
            )
    (folder / "report.md").write_text(render(plan, final, cells))
    write_json(
        folder / "manifest.json",
        {
            "plan": plan.model_dump(mode="json"),
            "source_sha256": source_hash(),
            "traces": sorted({row.trace_sha256 for row in rows}),
            "picks": {"/".join(k): p.model_dump(mode="json") for k, p in picks.items()},
        },
    )
    return folder


def _as_frozen(frozen: FrozenPolicies, scenario: str) -> Picks:
    picks = frozen.scenarios[scenario]
    kept = {k: picks.policies[k] for k in ("cold", picks.conventional, picks.predictive)}
    return picks.model_copy(update={"policies": kept})


def _marks(cell: Cell) -> str:
    return ("†" if cell.cold_by_deadline < COLD_SERVES else "") + ("‡" if cell.at_edge else "")


def render(plan: SensitivityPlan, final: FinalPlan, cells: Sequence[Cell]) -> str:
    """Write the Markdown report, generated only from replay rows."""
    lines = [
        "# Sensitivity to prices, start-up times, sessions and traffic",
        "",
        "Simulated development data and assumed prices. Tuned separately for each condition on "
        f"seeds {list(plan.tune.seeds)}, evaluated on seeds {list(plan.evaluate.seeds)}, days "
        f"{plan.evaluate.days[0]:g} to {plan.evaluate.days[1]:g}.",
        "",
        "Changes compare the predictive with the conventional policy in cost above cold start; "
        f"negative means cheaper. Brackets hold {final.confidence:.0%} confidence intervals.",
        "",
        f"† Cold start served under {COLD_SERVES:.0%} by the deadline, so it avoids session costs "
        "that both policies pay. Percentages are then understated; compare total cost.",
        "‡ A compared policy was tuned to the smallest or largest reserve tried.",
    ]
    for scenario in dict.fromkeys(c.outcome.scenario for c in cells):
        lines += [
            "",
            f"## {scenario}",
            "",
            "| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned "
            "| Change at equal service | Change in total cost | Finding |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        mine = [c for c in cells if c.outcome.scenario == scenario]
        for cell in mine:
            o = cell.outcome
            own = f"; {o.own_level_seeds} seeds at own level" if o.own_level_seeds else ""
            lines.append(
                f"| {cell.condition}{_marks(cell)} | {o.picks.conventional} "
                f"| {o.conventional_share:.2%} | {o.picks.predictive} | {o.predictive_share:.2%} "
                f"| {interval_text(o.chosen)} | {interval_text(o.equal)}{own} "
                f"| {o.total_change:+.1%} | {o.claim} |"
            )
        lines += [
            "",
            "Without retuning (settings frozen in Phase 4):",
            "",
            "| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change "
            "| Change in total cost |",
            "|---|---|---|---|---|---|---|",
        ]
        for cell in mine:
            o = cell.untuned
            lines.append(
                f"| {cell.condition} | {o.picks.conventional} | {o.conventional_share:.2%} "
                f"| {o.picks.predictive} | {o.predictive_share:.2%} "
                f"| {interval_text(o.chosen)} | {o.total_change:+.1%} |"
            )
    return "\n".join(lines) + "\n"
