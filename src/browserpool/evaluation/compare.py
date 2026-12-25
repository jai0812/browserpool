"""Tune policies on one set of demand, then compare the winners on another.

Every policy sees the same requests, limits and emergency rules, and gets the same number of
candidate settings. Held-out seeds and days are refused here.
"""

import csv
import hashlib
import json
import multiprocessing as mp
import os
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, TypeAdapter

from browserpool.config import Config, Probability
from browserpool.controller.specs import POLICY_SPEC, ForecastSpec, PolicySpec
from browserpool.evaluation.files import source_hash, write_json
from browserpool.evaluation.runs import RunRequest, execute
from browserpool.evaluation.splits import Days, Splits, load_yaml
from browserpool.evaluation.summary import (
    CONVENTIONAL,
    PREDICTIVE,
    equal_service,
    head_to_head,
)
from browserpool.evaluation.tapes import TapeRequest, load_or_build, request_for


class Portion(Config):
    seeds: Annotated[tuple[int, ...], Field(min_length=1)]
    days: Days


class Targets(Config):
    share_within_1s: Probability = 0.99
    share_by_deadline: Probability = 0.995


class Comparison(Config):
    comparison_id: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]*$")]
    splits: str
    scenarios: Annotated[tuple[str, ...], Field(min_length=1)]
    tune: Portion
    evaluate: Portion
    targets: Targets = Targets()
    candidates_per_policy: Annotated[int, Field(gt=0)] = 12
    forecast_settings: str | None = None
    grids: Annotated[tuple[dict[str, Any], ...], Field(min_length=1)]

    def candidates(self) -> dict[str, list[PolicySpec]]:
        """Expand each grid. Policies with settings must all have the same number to try."""
        expanded: dict[str, list[PolicySpec]] = {}
        for grid in self.grids:
            keys = [k for k in grid if k != "kind"]
            values = [grid[k] if isinstance(grid[k], list) else [grid[k]] for k in keys]
            specs = [
                POLICY_SPEC.validate_python(
                    {"kind": grid["kind"], **dict(zip(keys, v, strict=True))}
                )
                for v in product(*values)
            ]
            if keys and len(specs) != self.candidates_per_policy:
                raise ValueError(
                    f"{grid['kind']} has {len(specs)} candidates, not {self.candidates_per_policy}"
                )
            if specs[0].kind in expanded:
                raise ValueError(f"{specs[0].kind} is listed twice")
            expanded[specs[0].kind] = specs
        return expanded


@dataclass(frozen=True, slots=True)
class Row:
    """One replay. Counts are kept so that results can be pooled correctly."""

    phase: str
    scenario: str
    seed: int
    policy: str
    settings: str
    run_id: str
    trace_sha256: str
    offered: int
    eligible_1s: int
    ready_within_1s: int
    eligible_deadline: int
    ready_by_deadline: int
    warm_hits: int
    ready: int
    rejected: int
    canceled: int
    timeout: int
    censored: int
    p50_ready_s: float | None
    p95_ready_s: float | None
    p99_ready_s: float | None
    idle_seconds: float
    busy_seconds: float
    launches: int
    boot_failures: int
    peak_resident: int
    cost_usd: float
    fallback_share: float = 0.0
    """Share of decisions in which a forecast was not trusted."""


def _replay(job: tuple[str, RunRequest]) -> Row:
    phase, request = job
    run = execute(request)
    s, latency = run.summary, run.summary.ready_latency_s or {}
    settings = request.policy.model_dump(mode="json", exclude={"kind"})
    return Row(
        phase=phase,
        scenario=run.trace.scenario_id,
        seed=request.seed,
        policy=request.policy.kind,
        settings=json.dumps(settings, sort_keys=True),
        run_id=run.run_id,
        trace_sha256=run.manifest["trace_sha256"],
        offered=s.offered,
        eligible_1s=s.eligible_1s,
        ready_within_1s=s.ready_within_1s,
        eligible_deadline=s.eligible_deadline,
        ready_by_deadline=s.ready_by_deadline,
        warm_hits=s.warm_hits,
        ready=s.dispositions["ready"],
        rejected=s.dispositions["rejected"],
        canceled=s.dispositions["canceled"],
        timeout=s.dispositions["timeout"],
        censored=s.dispositions["censored"],
        p50_ready_s=latency.get("p50"),
        p95_ready_s=latency.get("p95"),
        p99_ready_s=latency.get("p99"),
        idle_seconds=s.state_seconds["ready"],
        busy_seconds=s.state_seconds["busy"],
        launches=s.launches,
        boot_failures=run.result.boot_failures,
        peak_resident=run.result.peak_resident,
        cost_usd=s.total_cost_usd,
        fallback_share=sum(n for r, n in run.decisions.items() if r.startswith("fallback"))
        / max(sum(run.decisions.values()), 1),
    )


@dataclass(frozen=True, slots=True)
class Pooled:
    """Several seeds added together before any ratio is taken."""

    scenario: str
    policy: str
    settings: str
    share_within_1s: float
    share_by_deadline: float
    cost_usd: float
    idle_hours: float
    launches: int
    ready: int

    def meets(self, targets: Targets) -> bool:
        return (
            self.share_within_1s >= targets.share_within_1s
            and self.share_by_deadline >= targets.share_by_deadline
        )


def pool(rows: Sequence[Row]) -> list[Pooled]:
    groups: dict[tuple[str, str, str], list[Row]] = defaultdict(list)
    for row in rows:
        groups[row.scenario, row.policy, row.settings].append(row)

    def share(part: int, whole: int) -> float:
        return part / whole if whole else float("nan")

    return [
        Pooled(
            scenario,
            policy,
            settings,
            share(sum(r.ready_within_1s for r in g), sum(r.eligible_1s for r in g)),
            share(sum(r.ready_by_deadline for r in g), sum(r.eligible_deadline for r in g)),
            sum(r.cost_usd for r in g),
            sum(r.idle_seconds for r in g) / 3600,
            sum(r.launches for r in g),
            sum(r.ready for r in g),
        )
        for (scenario, policy, settings), g in groups.items()
    ]


def choose(options: Sequence[Pooled], targets: Targets) -> Pooled:
    """Pick the cheapest option that meets the targets; if none does, the fewest fast misses.

    Ties go to less idle time and then fewer launches.
    """
    feasible = [o for o in options if o.meets(targets)]
    if feasible:
        return min(feasible, key=lambda o: (o.cost_usd, o.idle_hours, o.launches))
    return min(options, key=lambda o: (-o.share_within_1s, o.cost_usd, o.idle_hours))


def check_fairness(rows: Sequence[Row]) -> None:
    """Fail unless every policy was judged on exactly the same requests."""
    demand: dict[tuple[str, str, int], tuple[str, int, int, int]] = {}
    for row in rows:
        key = row.phase, row.scenario, row.seed
        facts = row.trace_sha256, row.offered, row.eligible_1s, row.eligible_deadline
        if demand.setdefault(key, facts) != facts:
            raise AssertionError(f"policies saw different demand in {key}")


def run_all(jobs: list[tuple[str, RunRequest]], workers: int) -> list[Row]:
    if workers == 1:
        return [_replay(job) for job in jobs]
    with mp.get_context("spawn").Pool(workers) as processes:
        return processes.map(_replay, jobs, chunksize=max(1, min(12, len(jobs) // workers)))


def prepare_tapes(needed: set[TapeRequest], cache: Path, workers: int) -> None:
    """Train every model that will be needed, so that replays only read finished forecasts."""
    # Trees take longest, so start them first.
    jobs = sorted(needed, key=lambda r: (not r.model.startswith("tree"), r.model, r.identity()))
    if workers == 1 or len(jobs) < 2:
        for job in jobs:
            _build(job, cache)
        return
    with mp.get_context("spawn").Pool(min(workers, len(jobs))) as processes:
        processes.starmap(_build, [(job, cache) for job in jobs], chunksize=1)


def write_rows(path: Path, rows: Sequence[Row]) -> None:
    partial = path.with_name(path.name + ".partial")
    with partial.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(Row.__dataclass_fields__))
        writer.writeheader()
        writer.writerows(asdict(row) for row in rows)
    os.replace(partial, path)


def read_rows(path: Path) -> list[Row]:
    with path.open(newline="") as file:
        table = [{k: v or None for k, v in line.items()} for line in csv.DictReader(file)]
    return TypeAdapter(list[Row]).validate_python(table)


def _build(request: TapeRequest, cache: Path) -> None:
    load_or_build(request, cache)


def compare(path: Path, output: Path, workers: int) -> Path:
    """Run a comparison file, write its results and return the folder."""
    spec = Comparison.model_validate(load_yaml(path))
    splits = Splits.model_validate(load_yaml(path.parent / spec.splits))
    for portion in (spec.tune, spec.evaluate):
        splits.refuse_held_out(portion.seeds, portion.days)
    if set(spec.tune.seeds) & set(spec.evaluate.seeds):
        raise ValueError("tuning and evaluation must use different seeds")
    candidates = spec.candidates()
    paths = [(path.parent / name).resolve() for name in spec.scenarios]
    settings = path.parent / spec.forecast_settings if spec.forecast_settings else None
    tapes = output.parent / "tapes"
    needed = {
        request_for(policy, scenario, seed, portion.days, settings)
        for policies in candidates.values()
        for policy in policies
        if isinstance(policy, ForecastSpec)
        for portion in (spec.tune, spec.evaluate)
        for seed in portion.seeds
        for scenario in paths
    }
    prepare_tapes(needed, tapes, workers)

    def job(phase: str, scenario: Path, seed: int, policy: PolicySpec) -> tuple[str, RunRequest]:
        days = (spec.tune if phase == "tune" else spec.evaluate).days
        return phase, RunRequest(scenario, seed, days, splits.train_days, policy, settings, tapes)

    tuning = run_all(
        [
            job("tune", scenario, seed, policy)
            for scenario in paths
            for seed in spec.tune.seeds
            for policies in candidates.values()
            for policy in policies
        ],
        workers,
    )
    by_policy: dict[tuple[str, str], list[Pooled]] = defaultdict(list)
    for option in pool(tuning):
        by_policy[option.scenario, option.policy].append(option)
    chosen = {key: choose(options, spec.targets) for key, options in by_policy.items()}

    ids = {row.scenario for row in tuning}
    named = {p: next(i for i in ids if p.stem == i) for p in paths}
    evaluation = run_all(
        [
            job(
                "evaluate",
                scenario,
                seed,
                POLICY_SPEC.validate_python(
                    {"kind": kind, **json.loads(chosen[named[scenario], kind].settings)}
                ),
            )
            for scenario in paths
            for seed in spec.evaluate.seeds
            for kind in candidates
        ],
        workers,
    )
    rows = tuning + evaluation
    check_fairness(rows)

    plan = {
        "comparison": spec.model_dump(mode="json"),
        "splits": splits.model_dump(mode="json"),
        "source_sha256": source_hash(),
        "traces": sorted({row.trace_sha256 for row in rows}),
    }
    digest = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:12]
    folder = output / f"{spec.comparison_id}-{digest}"
    folder.mkdir(parents=True, exist_ok=True)
    write_rows(folder / "results.csv", rows)
    (folder / "report.md").write_text(render(spec, tuning, evaluation, chosen))
    write_json(folder / "manifest.json", plan)
    return folder


def render(
    spec: Comparison,
    tuning: Sequence[Row],
    evaluation: Sequence[Row],
    chosen: dict[tuple[str, str], Pooled],
) -> str:
    """Write the Markdown report, generated only from saved rows."""
    lines = [
        f"# {spec.comparison_id}",
        "",
        "Simulated demand and assumed prices. "
        f"Tuned on seeds {list(spec.tune.seeds)}, evaluated on seeds {list(spec.evaluate.seeds)}, "
        f"days {spec.evaluate.days[0]:g} to {spec.evaluate.days[1]:g}.",
        f"Targets: {spec.targets.share_within_1s:.1%} ready within 1 s and "
        f"{spec.targets.share_by_deadline:.1%} by the deadline.",
        "",
        "| Scenario | Policy | Within 1 s | By deadline | Cost (USD) | Cost above cold start "
        "| Idle hours | Launches | Met targets in tuning | Met targets here |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    pooled = pool(evaluation)
    cold = {row.scenario: row.cost_usd for row in pooled if row.policy == "cold"}
    for row in pooled:
        extra = row.cost_usd - cold.get(row.scenario, float("nan"))
        tuned = chosen[row.scenario, row.policy].meets(spec.targets)
        lines.append(
            f"| {row.scenario} | {row.policy} | {row.share_within_1s:.2%} "
            f"| {row.share_by_deadline:.2%} | {row.cost_usd:.2f} | {extra:.2f} "
            f"| {row.idle_hours:.1f} | {row.launches} | {'yes' if tuned else 'no'} "
            f"| {'yes' if row.meets(spec.targets) else 'no'} |"
        )
    lines += _render_head_to_head(spec, evaluation, chosen)
    lines += _render_equal_service(spec, tuning)
    return "\n".join(lines) + "\n"


def _render_head_to_head(
    spec: Comparison, evaluation: Sequence[Row], chosen: dict[tuple[str, str], Pooled]
) -> list[str]:
    """Compare one policy of each kind. Both are picked on the tuning seeds alone."""
    kinds = {policy for _, policy in chosen}
    if "cold" not in kinds or not kinds & set(CONVENTIONAL) or not kinds & set(PREDICTIVE):
        return []
    lines = [
        "",
        "## Best conventional against best predictive policy",
        "",
        "Each is the cheapest that met the targets on the tuning seeds. The change is in cost "
        "above cold start; negative means that the predictive policy was cheaper.",
        "",
        "| Scenario | Conventional | Within 1 s | Predictive | Within 1 s "
        "| Change above cold start | Change by seed | Change in total cost |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for scenario in dict.fromkeys(row.scenario for row in evaluation):
        first, second = (
            choose([chosen[scenario, k] for k in group if k in kinds], spec.targets)
            for group in (CONVENTIONAL, PREDICTIVE)
        )
        h = head_to_head(evaluation, scenario, first.policy, second.policy)
        seeds = ", ".join(f"{c:+.0%}" for c in h.seed_changes)
        lines.append(
            f"| {scenario} | {h.conventional} | {h.conventional_share:.2%} | {h.predictive} "
            f"| {h.predictive_share:.2%} | {h.change:+.1%} | {seeds} | {h.total_change:+.1%} |"
        )
    return lines


def _render_equal_service(spec: Comparison, tuning: Sequence[Row]) -> list[str]:
    level = spec.targets.share_within_1s
    costs = equal_service(tuning, level)
    families = list(dict.fromkeys(family for _, family in costs))
    lines = [
        "",
        f"## Cost above cold start at exactly {level:.1%} within 1 s",
        "",
        "Interpolated between the settings tried on the tuning seeds. This removes differences "
        "in service, but describes the same data that the settings were chosen on.",
        "",
        "| Scenario | " + " | ".join(families) + " |",
        "|---|" + "---|" * len(families),
    ]
    for scenario in dict.fromkeys(row.scenario for row in tuning):
        values = [costs.get((scenario, family)) for family in families]
        cells = ["n/a" if v is None else f"{v:.2f}" for v in values]
        lines.append(f"| {scenario} | " + " | ".join(cells) + " |")
    return lines
