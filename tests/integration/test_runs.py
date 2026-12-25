"""T76-T90 where they apply so far: windows, fair comparisons, run records and the CLI."""

import csv
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import pytest
import yaml
from typer.testing import CliRunner

from browserpool.cli import app
from browserpool.config import load_scenario
from browserpool.controller.specs import POLICY_SPEC
from browserpool.evaluation import runs
from browserpool.evaluation.compare import (
    Comparison,
    Pooled,
    Row,
    Targets,
    check_fairness,
    choose,
    pool,
)
from browserpool.evaluation.runs import RunRequest, execute, save_run
from browserpool.evaluation.splits import Splits, load_yaml
from browserpool.evaluation.window import cut_platform, cut_telemetry, cut_trace, training_history
from browserpool.traces.generate import generate

ROOT = Path(__file__).parents[2]
SCENARIOS = ROOT / "configs" / "scenarios"
SPLITS = ROOT / "configs" / "splits.yaml"
W02, W11, W13 = (
    SCENARIOS / f"{n}.yaml"
    for n in ("w02-seasonal", "w11-slow-failing-boots", "w13-telemetry-defects")
)
FIXED = POLICY_SPEC.validate_python({"kind": "fixed", "target": 5})
SCHEDULED = POLICY_SPEC.validate_python({"kind": "scheduled", "quantile": 0.8, "buffer": 1})
cli = CliRunner()


def request(path: Path = W02, policy: object = FIXED, seed: int = 11) -> RunRequest:
    return RunRequest(path, seed, (28, 28.1), (0, 28), policy)  # type: ignore[arg-type]


def test_windows_keep_exactly_the_requests_inside() -> None:
    trace = generate(load_scenario(W02), 11)
    day = 86_400_000_000
    part = cut_trace(trace, 2, 3)
    inside = (trace.arrival_us >= 2 * day) & (trace.arrival_us < 3 * day)
    assert np.array_equal(part.arrival_us + 2 * day, trace.arrival_us[inside])
    assert np.array_equal(part.dwell_us, trace.dwell_us[inside])
    assert (part.start - trace.start).days == 2
    with pytest.raises(ValueError, match="not inside"):
        cut_trace(trace, 55, 57)


def test_windows_carry_platform_events_with_them() -> None:
    scenario = load_scenario(W11)
    fault_day = 4_190_400 / 86_400  # 48.5
    config = cut_platform(scenario, 47, 49)
    assert [(i.start_s, i.end_s) for i in config.incidents] == [(43_200, 50_400)]
    assert [(f.at_s, f.down_s) for f in config.host_faults] == [((fault_day - 47) * 86_400, 1800)]
    assert cut_platform(scenario, 10, 20).incidents == ()
    halfway = cut_platform(scenario, 11 / 24, 1)
    assert halfway.incidents[0].start_s == 0
    assert halfway.incidents[0].end_s == 3600
    gaps = cut_telemetry(load_scenario(W13).telemetry, 0, 1).gaps
    assert [(g.start_s, g.end_s) for g in gaps] == [(32_400, 34_200)]


def test_training_history_ignores_everything_after_training() -> None:
    scenario = load_scenario(W02)
    trace = generate(scenario, 11)
    later = trace.arrival_us >= 28 * 86_400_000_000
    # Remove all later demand. What the policy learns must not change.
    changed = replace(
        trace,
        **{
            name: getattr(trace, name)[~later]
            for name in (
                "arrival_us",
                "dwell_us",
                "deadline_us",
                "cancel_us",
                "timeout_us",
                "profile",
                "tenant",
            )
        },
    )
    first, second = (training_history(t, scenario, (0, 28), 28) for t in (trace, changed))
    assert np.array_equal(first.counts["standard"], second.counts["standard"])
    with pytest.raises(ValueError, match="before the replay"):
        training_history(trace, scenario, (0, 28), 27)


@pytest.mark.parametrize("policy", [FIXED, SCHEDULED], ids=["fixed", "scheduled"])
def test_t76_repeating_a_run_gives_identical_records(tmp_path: Path, policy: object) -> None:
    first, second = (
        save_run(execute(request(policy=policy)), tmp_path / name) for name in ("a", "b")
    )
    assert first.name == second.name
    for name in ("manifest.json", "summary.json", "requests.parquet"):
        assert (first / name).read_bytes() == (second / name).read_bytes()


def test_run_ids_change_with_every_input() -> None:
    ids = {
        execute(r).run_id
        for r in (
            request(),
            request(seed=17),
            request(policy=SCHEDULED),
            request(policy=POLICY_SPEC.validate_python({"kind": "fixed", "target": 6})),
            request(path=W13),
        )
    }
    assert len(ids) == 5


def test_saved_requests_agree_with_the_summary(tmp_path: Path) -> None:
    run = execute(request())
    table = pq.read_table(save_run(run, tmp_path) / "requests.parquet")
    kinds = table["disposition"].to_pylist()
    assert {k: kinds.count(k) for k in set(kinds)} == {
        k: v for k, v in run.summary.dispositions.items() if v
    }


# --- selection and fairness -------------------------------------------------------------------


def row(**changes: object) -> Row:
    values: dict[str, object] = dict.fromkeys(Row.__dataclass_fields__, 0)
    values |= {"phase": "tune", "scenario": "s", "policy": "p", "settings": "{}", "run_id": "r"}
    values |= {"trace_sha256": "t", "offered": 10, "eligible_1s": 10, "eligible_deadline": 10}
    return Row(**{**values, **changes})  # type: ignore[arg-type]


def test_t77_unequal_demand_is_refused() -> None:
    check_fairness([row(policy="a"), row(policy="b")])
    for change in ({"trace_sha256": "other"}, {"eligible_1s": 9}, {"offered": 11}):
        with pytest.raises(AssertionError, match="different demand"):
            check_fairness([row(policy="a"), row(policy="b", **change)])


def test_seeds_are_pooled_by_counts_not_by_averaging_shares() -> None:
    small = row(seed=1, eligible_1s=10, ready_within_1s=0)
    large = row(seed=2, eligible_1s=990, ready_within_1s=990)
    assert pool([small, large])[0].share_within_1s == 0.99


def option(fast: float, cost: float, idle: float = 1, launches: int = 1) -> Pooled:
    return Pooled("s", "p", "{}", fast, 1.0, cost, idle, launches, 1)


def test_the_cheapest_option_that_meets_the_targets_wins() -> None:
    targets = Targets()
    options = [option(0.98, 1), option(0.995, 3), option(0.99, 2), option(1.0, 9)]
    assert choose(options, targets).cost_usd == 2
    assert choose([option(0.5, 1), option(0.9, 5)], targets).share_within_1s == 0.9
    assert choose([option(1, 2, idle=5), option(1, 2, idle=3)], targets).idle_hours == 3


def test_held_out_data_is_locked() -> None:
    splits = Splits.model_validate(load_yaml(SPLITS))
    splits.refuse_held_out([11, 31], (28, 45))
    for seeds, days in (([101], (0, 1)), ([201], (0, 1)), ([11], (44, 45.1))):
        with pytest.raises(ValueError, match="held out"):
            splits.refuse_held_out(seeds, days)
    values = splits.model_dump()
    with pytest.raises(ValueError, match="only one group"):
        Splits.model_validate({**values, "test_seeds": [11]})
    with pytest.raises(ValueError, match="overlap"):
        Splits.model_validate({**values, "test_days": [40, 56]})


def test_every_tuned_policy_gets_the_same_budget() -> None:
    path = ROOT / "configs" / "experiments" / "baselines-development.yaml"
    values = load_yaml(path)
    sizes = {k: len(v) for k, v in Comparison.model_validate(values).candidates().items()}
    assert sizes.pop("cold") == 1
    assert set(sizes) == {"fixed", "reactive", "target_tracking", "scheduled"}
    assert set(sizes.values()) == {24}
    values["grids"][1]["target"].pop()
    with pytest.raises(ValueError, match="23 candidates"):
        Comparison.model_validate(values).candidates()


# --- command line -----------------------------------------------------------------------------


def test_t82_generate_validate_and_simulate(tmp_path: Path) -> None:
    made = cli.invoke(
        app, ["generate", "--scenario", str(W02), "--seed", "11", "--output", str(tmp_path)]
    )
    assert made.exit_code == 0, made.output
    checked = cli.invoke(app, ["validate-trace", str(tmp_path / "w02-seasonal-11.parquet")])
    assert checked.exit_code == 0
    assert "valid" in checked.output
    done = simulate(tmp_path)
    assert done.exit_code == 0, done.output
    result = json.loads(done.stdout)
    assert 0 < result["share_within_1s"] <= 1
    assert (Path(result["run"]) / "manifest.json").exists()


def simulate(folder: Path, policy: str = '{"kind": "fixed", "target": 5}', **options: str):  # type: ignore[no-untyped-def]
    arguments = {
        "scenario": str(W02),
        "policy": policy,
        "splits": str(SPLITS),
        "output": str(folder),
    }
    flat = [part for k, v in {**arguments, **options}.items() for part in (f"--{k}", v)]
    return cli.invoke(app, ["simulate", *flat, "--days", "28", "28.05"])


def test_t83_t84_bad_input_gives_a_clear_error_and_no_output(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump({**load_yaml(W02), "colour": "red"}))
    out = tmp_path / "out"
    cases = {
        "colour": simulate(out, scenario=str(bad)),
        "magic": simulate(out, policy='{"kind": "magic"}'),
        "held out": simulate(out, seed="101"),
    }
    for expected, result in cases.items():
        assert result.exit_code == 1
        assert expected in result.stderr
        assert "Traceback" not in result.output
    assert not out.exists()


def test_t89_help_lists_every_command() -> None:
    result = cli.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("generate", "validate-trace", "simulate", "compare"):
        assert command in result.output


def test_t90_a_crash_leaves_a_diagnosis_not_a_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(*_: object) -> None:
        raise RuntimeError("engine stopped")

    monkeypatch.setattr(runs, "summarize", crash)
    result = simulate(tmp_path)
    assert result.exit_code == 1
    failure = next(tmp_path.glob("failed-*/failure.json"))
    content = json.loads(failure.read_text())
    assert "engine stopped" in content["error"]
    assert str(Path.home()) not in failure.read_text()
    assert not list(tmp_path.rglob("manifest.json"))


def test_comparisons_are_repeatable_and_independent_of_worker_count(tmp_path: Path) -> None:
    config = str(ROOT / "configs" / "experiments" / "smoke.yaml")
    folders = []
    for workers in ("1", "3"):
        output = tmp_path / workers / "comparisons"  # Forecasts are cached beside this folder.
        result = cli.invoke(
            app, ["compare", "--config", config, "--workers", workers, "--output", str(output)]
        )
        assert result.exit_code == 0, result.output
        folders.append(next(output.iterdir()))
    for name in ("results.csv", "report.md", "manifest.json"):
        assert (folders[0] / name).read_bytes() == (folders[1] / name).read_bytes()
    with (folders[0] / "results.csv").open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 2 * (1 + 7 * 2) + 2 * 8
    assert len({r["run_id"] for r in rows}) == len(rows)
