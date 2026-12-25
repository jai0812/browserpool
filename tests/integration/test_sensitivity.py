"""Sensitivity runs: only the named assumption changes, and other prices are exact."""

from pathlib import Path

import numpy as np
import pytest
import yaml
from typer.testing import CliRunner

from browserpool.cli import app
from browserpool.config import Costs, Exponential, LogNormal, Scenario, load_scenario
from browserpool.controller.specs import POLICY_SPEC
from browserpool.evaluation.compare import _replay, read_rows
from browserpool.evaluation.final import Picks
from browserpool.evaluation.forecast_study import load_series
from browserpool.evaluation.runs import RunRequest
from browserpool.evaluation.sensitivity import (
    Condition,
    Prices,
    SensitivityPlan,
    _at_edge,
    change,
    reprice,
    sensitivity,
    slow_boot_s,
)
from browserpool.evaluation.splits import Splits, load_yaml
from browserpool.evaluation.tapes import TapeRequest

ROOT = Path(__file__).parents[2]
CONFIGS = ROOT / "configs"
W03 = CONFIGS / "scenarios" / "w03-scheduled-batches.yaml"
SETTINGS = CONFIGS / "forecast-settings.yaml"


def saved(folder: Path, scenario: Scenario, name: str) -> Path:
    path = folder / name / W03.name
    path.parent.mkdir()
    path.write_text(yaml.safe_dump(scenario.model_dump(mode="json")))
    return path


def test_the_usual_condition_changes_nothing() -> None:
    for path in (CONFIGS / "scenarios").glob("*.yaml"):
        usual = load_scenario(path)
        assert change(usual, Condition(name="usual")) == usual


def test_each_condition_changes_only_what_it_names() -> None:
    usual = load_scenario(W03)
    slow = change(usual, Condition(name="a", boot=5))
    boot = slow.simulator.profiles["standard"].boot
    assert boot == LogNormal(median_s=10, p95_s=40, max_s=300)
    assert slow_boot_s(slow) == 40
    assert slow.trace == usual.trace
    assert slow.simulator.max_instances == usual.simulator.max_instances

    long = change(usual, Condition(name="b", sessions=2))
    assert long.trace.arrivals == usual.trace.arrivals
    assert long.trace.dwell.short.median_s == 2 * usual.trace.dwell.short.median_s
    assert long.simulator.max_session_s == 3600
    assert (long.simulator.max_instances, long.simulator.hosts) == (600, 20)
    assert long.simulator.launches_per_interval == usual.simulator.launches_per_interval

    small = change(usual, Condition(name="c", traffic=0.25))
    assert small.trace.arrivals.base_rate_per_s == pytest.approx(0.025)
    assert [b.size for b in small.trace.arrivals.batches] == [15, 10]
    assert (small.simulator.max_instances, small.simulator.hosts) == (75, 3)
    assert small.trace.dwell == usual.trace.dwell

    odd = usual.simulator.profiles["standard"].model_copy(update={"boot": Exponential(mean_s=2)})
    strange = usual.model_copy(
        update={"simulator": usual.simulator.model_copy(update={"profiles": {"standard": odd}})}
    )
    with pytest.raises(ValueError, match="lognormal"):
        change(strange, Condition(name="d", boot=2))


def test_forecasts_are_shared_only_between_equal_demand(tmp_path: Path) -> None:
    usual = load_scenario(W03)

    def tape(path: Path) -> TapeRequest:
        return TapeRequest(path, 11, (28, 29), "poisson_linear", SETTINGS)

    machine = saved(tmp_path, change(usual, Condition(name="a", boot=5, sessions=2)), "a")
    busier = saved(tmp_path, change(usual, Condition(name="b", traffic=4)), "b")
    assert tape(machine).identity() == tape(W03).identity()
    assert tape(busier).identity() != tape(W03).identity()
    # The shared name is honest: a model sees exactly the same counts.
    first, second = (load_series(p, 11, 3)["standard"].history for p in (W03, machine))
    assert np.array_equal(first.counts, second.counts)
    assert np.array_equal(first.observed, second.observed)


def test_other_prices_match_a_real_replay(tmp_path: Path) -> None:
    usual = load_scenario(W03)
    costs = Costs(ready_usd_per_hour=0.08, usd_per_launch=0.005)
    dear = usual.model_copy(
        update={"simulator": usual.simulator.model_copy(update={"costs": costs})}
    )
    policy = POLICY_SPEC.validate_python({"kind": "fixed", "target": 6})
    rows = [
        _replay(("x", RunRequest(path, 11, (28, 28.1), (0, 28), policy)))
        for path in (W03, saved(tmp_path, dear, "dear"))
    ]
    repriced = reprice(rows[0], usual.simulator.costs, Prices(name="p", idle=2, launch=5))
    assert rows[0].cost_usd < rows[1].cost_usd
    assert repriced.cost_usd == pytest.approx(rows[1].cost_usd, rel=1e-12)


def test_the_timetable_uses_the_usual_slow_boot() -> None:
    policy = POLICY_SPEC.validate_python({"kind": "scheduled", "quantile": 0.95})
    quick, slow = (
        _replay(("x", RunRequest(W03, 11, (28, 28.1), (0, 28), policy, slow_boot_s=s)))
        for s in (8, 40)
    )
    assert slow.idle_seconds > quick.idle_seconds


def test_a_reserve_at_the_edge_of_the_grid_is_flagged() -> None:
    grid = {
        "fixed": [POLICY_SPEC.validate_python({"kind": "fixed", "target": t}) for t in (1, 5, 9)],
        "predictive_point": [
            POLICY_SPEC.validate_python({"kind": "predictive_point", "model": "ewma", "safety": s})
            for s in (0, 1, 2)
        ],
    }
    picks = Picks(
        met_targets=True,
        conventional="fixed",
        predictive="predictive_point",
        policies={
            "cold": {},
            "fixed": {"target": 9},
            "predictive_point": {"model": "ewma", "safety": 1},
        },
    )
    assert _at_edge(picks, grid) == ("fixed",)


@pytest.fixture
def tiny(tmp_path: Path) -> Path:
    comparison = {
        **load_yaml(CONFIGS / "experiments" / "smoke.yaml"),
        "candidates_per_policy": 2,
        "grids": [
            {"kind": "cold"},
            {"kind": "fixed", "target": [4, 12]},
            {"kind": "predictive_point", "model": "seasonal_naive", "safety": [1, 6]},
            {"kind": "true_rate", "safety": [1, 2]},
        ],
    }
    content = {
        **load_yaml(CONFIGS / "sensitivity.yaml"),
        **{
            name: str(CONFIGS / file)
            for name, file in (
                ("splits", "splits.yaml"),
                ("forecast_settings", "forecast-settings.yaml"),
                ("final_plan", "final-test.yaml"),
            )
        },
        "comparison": "comparison.yaml",
        "scenarios": [str(W03)],
        "tune": {"seeds": [11], "days": [28, 28.05]},
        "evaluate": {"seeds": [31, 37], "days": [28, 28.05]},
        "conditions": [{"name": "usual"}, {"name": "slow", "boot": 2}],
        "prices": [{"name": "dear", "idle": 4}],
    }
    (tmp_path / "comparison.yaml").write_text(yaml.safe_dump(comparison))
    (tmp_path / "plan.yaml").write_text(yaml.safe_dump(content))
    return tmp_path


def test_a_small_run_reports_every_cell_and_repeats_exactly(tiny: Path) -> None:
    output = tiny / "out" / "sensitivity"
    arguments = ["sensitivity", "--config", str(tiny / "plan.yaml"), "--output", str(output)]
    result = CliRunner().invoke(app, [*arguments, "--workers", "1"])
    assert result.exit_code == 0, result.output
    for name in ("usual", "slow", "dear"):  # Tuned, then not retuned.
        assert result.output.count(f"\n| {name}") == 2
    (folder,) = output.iterdir()
    rows = read_rows(folder / "results.csv")
    assert {r.phase for r in rows} == {f"{c}/{p}" for c in ("usual", "slow")
                                       for p in ("tune", "evaluate")}  # fmt: skip
    assert "true_rate" not in {r.policy for r in rows}
    before = (folder / "results.csv").read_bytes()
    assert sensitivity(tiny / "plan.yaml", output, 1) == folder
    assert (folder / "results.csv").read_bytes() == before


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("evaluate", {"seeds": [31, 101], "days": [28, 29]}, "held out"),
        ("evaluate", {"seeds": [31, 37], "days": [40, 46]}, "held out"),
        ("evaluate", {"seeds": [11, 37], "days": [28, 29]}, "different seeds"),
    ],
)
def test_held_out_or_shared_seeds_are_refused(
    tiny: Path, field: str, value: dict[str, list[int]], message: str
) -> None:
    content = load_yaml(tiny / "plan.yaml")
    content[field] = value
    (tiny / "plan.yaml").write_text(yaml.safe_dump(content))
    with pytest.raises(ValueError, match=message):
        sensitivity(tiny / "plan.yaml", tiny / "out", 1)


def test_the_real_plan_uses_development_data_and_starts_from_usual() -> None:
    plan = SensitivityPlan.model_validate(load_yaml(CONFIGS / "sensitivity.yaml"))
    splits = Splits.model_validate(load_yaml(CONFIGS / plan.splits))
    for portion in (plan.tune, plan.evaluate):
        splits.refuse_held_out(portion.seeds, portion.days)
    # Prices are applied to the first condition, which must therefore be the usual one.
    assert plan.conditions[0] == Condition(name="usual")
