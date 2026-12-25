"""The final test: frozen policies, replayed once on demand that nothing has seen.

The same code and plan run a rehearsal on data already used, so that problems are found
before the held-out data is opened.
"""

import hashlib
import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import fmean
from typing import Annotated, Any, Self

import yaml
from pydantic import Field, model_validator

from browserpool.config import Config, NonNegative, Probability
from browserpool.controller.specs import POLICY_SPEC, ForecastSpec, PolicySpec
from browserpool.evaluation.compare import (
    Pooled,
    Row,
    Targets,
    check_fairness,
    choose,
    pool,
    prepare_tapes,
    read_rows,
    run_all,
    write_rows,
)
from browserpool.evaluation.files import source_hash, write_json
from browserpool.evaluation.intervals import Interval, seed_interval, verdict
from browserpool.evaluation.runs import RunRequest
from browserpool.evaluation.splits import Days, Splits, load_yaml
from browserpool.evaluation.summary import CONVENTIONAL, PREDICTIVE, cost_at
from browserpool.evaluation.tapes import request_for

Seeds = Annotated[tuple[int, ...], Field(min_length=2)]


class Picks(Config):
    """The frozen settings of every policy, and which two are compared."""

    met_targets: bool
    conventional: str
    predictive: str
    policies: dict[str, dict[str, Any]]

    @model_validator(mode="after")
    def _usable(self) -> Self:
        if "cold" not in self.policies:
            raise ValueError("cold start is needed as the reference")
        for kind in (self.conventional, self.predictive, *self.policies):
            self.spec(kind)
        return self

    def spec(self, kind: str, **changes: Any) -> PolicySpec:
        if kind not in self.policies:
            raise ValueError(f"no settings for {kind}")
        return POLICY_SPEC.validate_python({"kind": kind, **self.policies[kind], **changes})


class FrozenPolicies(Config):
    source: str
    scenarios: dict[str, Picks]
    transfer: Picks
    """One setting per policy for demand it was never tuned on."""


class Sample(Config):
    seeds: Seeds
    unseen_seeds: Seeds
    unseen_scenario: str
    days: Days
    timetable_days: Days


class FinalPlan(Config):
    plan_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]*$")]
    splits: str
    forecast_settings: str
    policies: str
    scenarios: Annotated[tuple[str, ...], Field(min_length=1)]
    primary: Annotated[tuple[str, ...], Field(min_length=1)]
    held_out: Sample
    rehearsal: Sample
    targets: Targets
    confidence: Annotated[float, Field(gt=0, lt=1)]
    savings_goal: Probability
    largest_service_drop: NonNegative
    negligible_change: NonNegative
    ladders: dict[str, dict[str, tuple[float, ...]]]


@dataclass(frozen=True, slots=True)
class Outcome:
    scenario: str
    picks: Picks
    primary: bool
    conventional_share: float
    predictive_share: float
    chosen_changes: tuple[float, ...]
    equal_changes: tuple[float, ...] | None
    own_level_seeds: int
    """Seeds compared at the conventional policy's service, as the target was out of reach."""
    chosen: Interval
    equal: Interval | None
    total_change: float
    claim: str


# --- freezing ----------------------------------------------------------------------------------


def pick_pair(options: dict[str, Pooled], targets: Targets) -> Picks:
    """Pick the cheapest conventional and the cheapest predictive policy."""
    first, second = (
        choose([options[k] for k in group if k in options], targets)
        for group in (CONVENTIONAL, PREDICTIVE)
    )
    return Picks(
        met_targets=first.meets(targets) and second.meets(targets),
        conventional=first.policy,
        predictive=second.policy,
        policies={kind: json.loads(o.settings) for kind, o in options.items()},
    )


def frozen_from(rows: Sequence[Row], targets: Targets, source: str) -> FrozenPolicies:
    """Repeat a comparison's choices, using its tuning seeds only."""
    options = pool([row for row in rows if row.phase == "tune"])
    grouped: dict[str, dict[str, list[Pooled]]] = defaultdict(lambda: defaultdict(list))
    for option in options:
        grouped[option.scenario][option.policy].append(option)
    scenarios = {
        scenario: pick_pair({k: choose(o, targets) for k, o in kinds.items()}, targets)
        for scenario, kinds in grouped.items()
    }
    # For unknown demand, take the setting that met the targets in most scenarios, then the
    # cheapest. Scenarios that no policy can serve say nothing about this.
    reachable = {s for s, picks in scenarios.items() if picks.met_targets}
    if not reachable:
        raise ValueError("no scenario met the targets, so nothing can be transferred")
    general: dict[str, tuple[tuple[int, float], str]] = {}
    totals: dict[tuple[str, str], list[Pooled]] = defaultdict(list)
    for option in options:
        if option.scenario in reachable:
            totals[option.policy, option.settings].append(option)
    for (kind, settings), group in totals.items():
        rank = -sum(o.meets(targets) for o in group), sum(o.cost_usd for o in group)
        if kind not in general or rank < general[kind][0]:
            general[kind] = rank, settings

    def best(kinds: Sequence[str]) -> str:
        return min((k for k in kinds if k in general), key=lambda k: general[k][0])

    transfer = Picks(
        met_targets=True,
        conventional=best(CONVENTIONAL),
        predictive=best(PREDICTIVE),
        policies={kind: json.loads(settings) for kind, (_, settings) in general.items()},
    )
    return FrozenPolicies(source=source, scenarios=scenarios, transfer=transfer)


def freeze(results: Path, output: Path) -> None:
    frozen = frozen_from(read_rows(results), Targets(), results.parent.name)
    text = yaml.safe_dump(frozen.model_dump(mode="json"), sort_keys=False)
    output.write_text(
        "# Made by `browserpool freeze-policies` from tuning seeds only. Do not edit.\n" + text
    )


# --- running -----------------------------------------------------------------------------------


def reserve_settings(plan: FinalPlan, picks: Picks, kind: str) -> list[PolicySpec]:
    """The chosen policy at every reserve setting in the plan."""
    if kind not in plan.ladders:
        raise ValueError(f"the plan has no reserve settings for {kind}")
    ((name, values),) = plan.ladders[kind].items()
    return [picks.spec(kind, **{name: value}) for value in values]


def _open(record: Path, digest: str) -> None:
    """Record that held-out data is being read, and refuse to read it for another plan."""
    openings: list[dict[str, str]] = json.loads(record.read_text()) if record.exists() else []
    if any(opening["plan_sha256"] != digest for opening in openings):
        raise ValueError(
            "the held-out data was already opened for a different plan; "
            "a new plan needs new test seeds"
        )
    now = datetime.now(UTC).isoformat(timespec="seconds")
    openings.append({"opened": now, "plan_sha256": digest, "source_sha256": source_hash()})
    write_json(record, openings)


def _digest(content: Any) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def final_test(path: Path, output: Path, workers: int, *, open_held_out: bool = False) -> Path:
    """Run the plan on the rehearsal data, or once on the held-out data."""
    plan = FinalPlan.model_validate(load_yaml(path))
    here = path.parent
    splits = Splits.model_validate(load_yaml(here / plan.splits))
    frozen = FrozenPolicies.model_validate(load_yaml(here / plan.policies))
    settings = here / plan.forecast_settings
    sample = plan.held_out if open_held_out else plan.rehearsal
    reserved = splits.test_seeds, splits.unseen_family_seeds, splits.test_days
    if (plan.held_out.seeds, plan.held_out.unseen_seeds, plan.held_out.days) != reserved:
        raise ValueError("the final test must use exactly the held-out seeds and days")
    for seeds in (plan.rehearsal.seeds, plan.rehearsal.unseen_seeds):
        splits.refuse_held_out(seeds, plan.rehearsal.days)

    cases: list[tuple[Path, Picks, tuple[int, ...]]] = []
    for name in plan.scenarios:
        scenario = (here / name).resolve()
        if scenario.stem not in frozen.scenarios:
            raise ValueError(f"no frozen policies for {scenario.stem}")
        cases.append((scenario, frozen.scenarios[scenario.stem], sample.seeds))
    unknown = set(plan.primary) - {scenario.stem for scenario, _, _ in cases}
    if unknown:
        raise ValueError(f"primary scenarios are not in the plan: {sorted(unknown)}")
    unseen = (here / sample.unseen_scenario).resolve()
    cases.append((unseen, frozen.transfer, sample.unseen_seeds))

    files = {
        name: hashlib.sha256((here / name).read_bytes()).hexdigest()
        for name in (
            *plan.scenarios,
            plan.held_out.unseen_scenario,
            plan.splits,
            plan.policies,
            plan.forecast_settings,
        )
    }
    content = {"plan": plan.model_dump(mode="json"), "files": files}
    tapes = output.parent / "tapes"

    def request(scenario: Path, seed: int, policy: PolicySpec) -> RunRequest:
        return RunRequest(
            scenario, seed, sample.days, sample.timetable_days, policy, settings, tapes
        )

    jobs: list[tuple[str, RunRequest]] = []
    for scenario, picks, seeds in cases:
        fixed = [picks.spec(kind) for kind in picks.policies]
        ladder = [
            policy
            for kind in (picks.conventional, picks.predictive)
            if picks.met_targets
            for policy in reserve_settings(plan, picks, kind)
        ]
        for seed in seeds:
            jobs += [("frozen", request(scenario, seed, p)) for p in fixed]
            jobs += [("ladder", request(scenario, seed, p)) for p in ladder]

    if open_held_out:
        _open(here / "held-out-openings.json", _digest(content))
    prepare_tapes(
        {
            request_for(r.policy, r.scenario_path, r.seed, r.days, settings)
            for _, r in jobs
            if isinstance(r.policy, ForecastSpec)
        },
        tapes,
        workers,
    )
    rows = run_all(jobs, workers)
    check_fairness(rows)

    outcomes = [
        judge(plan, picks, [r for r in rows if r.scenario == scenario.stem], scenario.stem)
        for scenario, picks, _ in cases
    ]
    mode = "held-out" if open_held_out else "rehearsal"
    manifest = {
        **content,
        "mode": mode,
        "source_sha256": source_hash(),
        "traces": sorted({row.trace_sha256 for row in rows}),
    }
    folder = output / f"{plan.plan_id}-{mode}-{_digest(manifest)[:12]}"
    folder.mkdir(parents=True, exist_ok=True)
    write_rows(folder / "results.csv", rows)
    (folder / "report.md").write_text(render(plan, sample, mode, outcomes, rows))
    write_json(folder / "manifest.json", manifest)
    return folder


# --- judging -----------------------------------------------------------------------------------


def judge(plan: FinalPlan, picks: Picks, rows: Sequence[Row], scenario: str) -> Outcome:
    """Compare the two chosen policies seed by seed, as tuned and at equal service."""
    frozen = {(r.policy, r.seed): r for r in rows if r.phase == "frozen"}
    seeds = sorted({r.seed for r in rows})
    first, second = picks.conventional, picks.predictive

    def share(kind: str) -> float:
        group = [frozen[kind, s] for s in seeds]
        return sum(r.ready_within_1s for r in group) / sum(r.eligible_1s for r in group)

    def extra(kind: str, seed: int) -> float:
        return frozen[kind, seed].cost_usd - frozen["cold", seed].cost_usd

    def at_service(kind: str, seed: int, level: float) -> float | None:
        points = [
            (r.cost_usd - frozen["cold", seed].cost_usd, r.ready_within_1s / r.eligible_1s)
            for r in rows
            if r.phase == "ladder" and r.policy == kind and r.seed == seed
        ]
        return cost_at(points, level)

    changes = tuple(extra(second, s) / extra(first, s) - 1 for s in seeds)
    same_service: list[float] = []
    own_level_seeds = 0
    for seed in seeds:
        usual, new = (at_service(k, seed, plan.targets.share_within_1s) for k in (first, second))
        if usual is None or new is None:
            row = frozen[first, seed]
            own_level_seeds += 1
            usual = extra(first, seed)
            new = at_service(second, seed, row.ready_within_1s / row.eligible_1s)
        if new is not None:
            same_service.append(new / usual - 1)
    equal_changes = tuple(same_service) if len(same_service) == len(seeds) else None

    primary = scenario in plan.primary
    confidence = plan.confidence
    if primary:  # Bonferroni: all primary intervals hold together at the stated confidence.
        confidence = 1 - (1 - confidence) / len(plan.primary)
    chosen = seed_interval(changes, confidence)
    at_level = seed_interval(equal_changes, confidence) if equal_changes else None
    drop = share(first) - share(second)
    return Outcome(
        scenario=scenario,
        picks=picks,
        primary=primary,
        conventional_share=share(first),
        predictive_share=share(second),
        chosen_changes=changes,
        equal_changes=equal_changes,
        own_level_seeds=own_level_seeds,
        chosen=chosen,
        equal=at_level,
        total_change=sum(frozen[second, s].cost_usd for s in seeds)
        / sum(frozen[first, s].cost_usd for s in seeds)
        - 1,
        claim=verdict(
            chosen,
            at_level,
            plan.savings_goal,
            plan.negligible_change,
            drop,
            plan.largest_service_drop,
        )
        if picks.met_targets
        else "targets out of reach",
    )


def overall(outcomes: Sequence[Outcome], confidence: float) -> Interval:
    """Average change across scenarios with equal weight, so that none can be left out."""
    by_seed = zip(*(o.chosen_changes for o in outcomes), strict=True)
    return seed_interval([fmean(changes) for changes in by_seed], confidence)


def interval_text(interval: Interval | None) -> str:
    if interval is None:
        return "n/a"
    return f"{interval.mean:+.1%} ({interval.low:+.1%} to {interval.high:+.1%})"


def _note(outcome: Outcome) -> str:
    if outcome.equal is None or not outcome.own_level_seeds:
        return ""
    return f"; {outcome.own_level_seeds} of {outcome.equal.count} seeds at own level"


def render(
    plan: FinalPlan, sample: Sample, mode: str, outcomes: Sequence[Outcome], rows: Sequence[Row]
) -> str:
    """Write the Markdown report, generated only from saved rows."""
    title = {
        "held-out": "Final test on held-out data",
        "rehearsal": "Rehearsal of the final test (not evidence: this data was used before)",
    }[mode]
    wide = 1 - (1 - plan.confidence) / len(plan.primary)
    lines = [
        f"# {title}",
        "",
        f"Simulated demand and assumed prices. Days {sample.days[0]:g} to {sample.days[1]:g}, "
        f"seeds {list(sample.seeds)}; the unseen family uses seeds {list(sample.unseen_seeds)}. "
        "All settings were frozen beforehand.",
        "",
        "Changes compare the predictive with the conventional policy in cost above cold start; "
        "negative means that the predictive policy was cheaper. Brackets hold "
        f"{plan.confidence:.0%} confidence intervals from whole seeds, or {wide:.1%} for the "
        f"primary scenarios. The goal is a saving of {plan.savings_goal:.0%}.",
        "",
        f"Equal service means {plan.targets.share_within_1s:.0%} within 1 s. On seeds where both "
        "policies cannot be compared there, it means the service that the conventional policy "
        "gave as tuned (own level).",
    ]
    known, unseen = outcomes[:-1], outcomes[-1]
    groups = (
        ("Primary scenarios", [o for o in known if o.primary]),
        ("Other scenarios (exploratory)", [o for o in known if not o.primary]),
        ("Unseen demand family (exploratory)", [unseen]),
    )
    for heading, group in groups:
        lines += [
            "",
            f"## {heading}",
            "",
            "| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned "
            "| Change at equal service | Change in total cost | Finding |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        lines += [
            f"| {o.scenario} | {o.picks.conventional} | {o.conventional_share:.2%} "
            f"| {o.picks.predictive} | {o.predictive_share:.2%} | {interval_text(o.chosen)} "
            f"| {interval_text(o.equal)}{_note(o)} | {o.total_change:+.1%} | {o.claim} |"
            for o in group
        ]
    reachable = [o for o in known if o.picks.met_targets]
    if reachable:
        lines += [
            "",
            f"Average over the {len(reachable)} known scenarios with reachable targets, each "
            f"counted equally: {interval_text(overall(reachable, plan.confidence))}.",
        ]
    lines += [
        "",
        "## Every policy",
        "",
        "| Scenario | Policy | Within 1 s | By deadline | Cost (USD) | Cost above cold start "
        "| Met targets |",
        "|---|---|---|---|---|---|---|",
    ]
    pooled = pool([row for row in rows if row.phase == "frozen"])
    cold = {p.scenario: p.cost_usd for p in pooled if p.policy == "cold"}
    lines += [
        f"| {p.scenario} | {p.policy} | {p.share_within_1s:.2%} | {p.share_by_deadline:.2%} "
        f"| {p.cost_usd:.2f} | {p.cost_usd - cold[p.scenario]:.2f} "
        f"| {'yes' if p.meets(plan.targets) else 'no'} |"
        for p in pooled
    ]
    return "\n".join(lines) + "\n"
