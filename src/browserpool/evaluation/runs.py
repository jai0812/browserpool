"""Replay one policy, and record the run so that it can be repeated exactly."""

import hashlib
import json
import os
import platform
import time
import traceback
from dataclasses import asdict, dataclass
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from typing import Any, Protocol

import pyarrow as pa
import pyarrow.parquet as pq

from browserpool.config import Scenario, load_scenario, to_us
from browserpool.controller.forecast import ForecastTape
from browserpool.controller.predictive import PredictivePolicy
from browserpool.controller.specs import ForecastSpec, PolicySpec, ScheduledSpec, build_policy
from browserpool.controller.telemetry import DelayedTelemetry
from browserpool.evaluation.files import source_hash, write_json
from browserpool.evaluation.metrics import Summary, summarize
from browserpool.evaluation.tapes import load_or_build, request_for
from browserpool.evaluation.window import (
    cut_platform,
    cut_telemetry,
    cut_trace,
    training_history,
)
from browserpool.schemas import NEVER, Disposition, Policy, SessionOutcome, Trace
from browserpool.simulator.engine import Engine, RunResult
from browserpool.traces.generate import generate
from browserpool.traces.store import checksum

RUN_SCHEMA_VERSION = 1
PACKAGES = ("numpy", "pyarrow", "pydantic")


@dataclass(frozen=True, slots=True)
class RunRequest:
    """Everything that determines a run."""

    scenario_path: Path
    seed: int
    days: tuple[float, float]
    train_days: tuple[float, float]
    policy: PolicySpec
    forecast_settings: Path | None = None
    """Model settings, needed only by policies that use a forecast."""
    tape_cache: Path | None = None
    slow_boot_s: float = 8.0
    """The slow-boot time that every policy assumes until it has seen real boots."""


@dataclass(frozen=True, slots=True)
class Run:
    manifest: dict[str, Any]
    trace: Trace
    result: RunResult
    summary: Summary
    replay_seconds: float
    decisions: dict[str, int]
    """How often each reason applied, for policies that use a forecast."""

    @property
    def run_id(self) -> str:
        return str(self.manifest["run_id"])


class Watcher(Protocol):
    """Follows a replay while it happens. It must never change a decision."""

    def watch(
        self, policy: Policy, predictive: PredictivePolicy | None, tape: ForecastTape | None
    ) -> Policy:
        """Return a policy that passes every decision through unchanged."""
        ...

    def attach(self, engine: Engine) -> None: ...


@lru_cache(maxsize=2)
def _full_trace(path: Path, seed: int) -> tuple[Scenario, Trace]:
    scenario = load_scenario(path)
    return scenario, generate(scenario, seed)


def execute(request: RunRequest, watcher: Watcher | None = None) -> Run:
    scenario, full = _full_trace(request.scenario_path, request.seed)
    trace = cut_trace(full, *request.days)
    config = cut_platform(scenario, *request.days)
    telemetry = cut_telemetry(scenario.telemetry, *request.days)
    history = None
    if isinstance(request.policy, ScheduledSpec):
        history = training_history(full, scenario, request.train_days, request.days[0])
    tape = None
    forecast = None
    if isinstance(request.policy, ForecastSpec):
        asked = request_for(
            request.policy,
            request.scenario_path,
            request.seed,
            request.days,
            request.forecast_settings,
        )
        tape = load_or_build(asked, request.tape_cache)
        forecast = {**asked.describe(), "sha256": tape.checksum()}
    policy: Policy = build_policy(
        request.policy, config.decision_interval_s, history, tape, request.slow_boot_s
    )
    predictive = policy if isinstance(policy, PredictivePolicy) else None
    if telemetry.delay_s or telemetry.gaps:
        policy = DelayedTelemetry(policy, telemetry, to_us(config.decision_interval_s))

    if watcher is not None:
        policy = watcher.watch(policy, predictive, tape)
    engine = Engine(trace, config, policy)
    if watcher is not None:
        watcher.attach(engine)

    begin = time.perf_counter()
    result = engine.run()
    elapsed = time.perf_counter() - begin

    manifest: dict[str, Any] = {
        "schema_version": RUN_SCHEMA_VERSION,
        "kind": "simulated",
        "scenario_id": scenario.scenario_id,
        "seed": request.seed,
        "days": list(request.days),
        "train_days": list(request.train_days) if history else None,
        "trace_sha256": checksum(trace),
        "source_sha256": source_hash(),
        "policy": request.policy.model_dump(mode="json"),
        "slow_boot_s": request.slow_boot_s,
        "simulator": config.model_dump(mode="json"),
        "telemetry": telemetry.model_dump(mode="json"),
        "packages": {name: version(name) for name in PACKAGES},
    }
    if forecast:
        manifest["forecast"] = forecast
    identity = json.dumps(manifest, sort_keys=True).encode()
    manifest["run_id"] = (
        f"{scenario.scenario_id[:3]}-{request.policy.kind}-{request.seed}-"
        f"{hashlib.sha256(identity).hexdigest()[:12]}"
    )
    decisions = dict(sorted(predictive.reasons.items())) if predictive else {}
    return Run(manifest, trace, result, summarize(trace, result, config), elapsed, decisions)


def save_run(run: Run, directory: Path) -> Path:
    """Write requests, summary, environment and finally the manifest, which marks completion."""
    folder = directory / run.run_id
    folder.mkdir(parents=True, exist_ok=True)
    result = run.result

    def optional(name: str) -> pa.Array:
        values = getattr(result, name)
        return pa.array(values, mask=values == NEVER)

    table = pa.table(
        {
            "request_id": pa.array(range(len(run.trace)), type=pa.int64()),
            "arrival_us": pa.array(run.trace.arrival_us),
            "disposition": pa.DictionaryArray.from_arrays(
                result.disposition, [d.name.lower() for d in Disposition]
            ),
            "outcome": pa.DictionaryArray.from_arrays(
                result.outcome, [o.name.lower() for o in SessionOutcome]
            ),
            "assigned_us": optional("assigned_us"),
            "ready_us": optional("ready_us"),
            "ended_us": optional("ended_us"),
            "warm_hit": pa.array(result.warm_hit == 1),
        }
    )
    partial = folder / "requests.parquet.partial"
    pq.write_table(table, partial, compression="zstd")
    os.replace(partial, folder / "requests.parquet")
    write_json(folder / "summary.json", asdict(run.summary))
    if run.decisions:
        write_json(folder / "decisions.json", run.decisions)
    # Timings differ between repeats, so they stay out of the reproducible manifest.
    write_json(
        folder / "environment.json",
        {
            "machine": platform.machine(),
            "system": platform.system(),
            "python": platform.python_version(),
            "replay_seconds": run.replay_seconds,
        },
    )
    write_json(folder / "manifest.json", run.manifest)
    return folder


def save_failure(directory: Path, request: dict[str, Any], error: BaseException) -> Path:
    """Record a failed run without anything that looks like a result."""
    detail = "".join(traceback.format_exception(error))
    home = str(Path.home())
    content = {"status": "failed", "request": request, "error": detail.replace(home, "~")}
    name = hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()[:12]
    folder = directory / f"failed-{name}"
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / "failure.json", content)
    return folder
