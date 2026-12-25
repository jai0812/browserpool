"""The final test: frozen choices, one opening of held-out data, and the real plan."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml
from typer.testing import CliRunner

from browserpool.cli import app
from browserpool.config import load_scenario
from browserpool.evaluation import final
from browserpool.evaluation.compare import Row, Targets, read_rows, write_rows
from browserpool.evaluation.final import (
    FinalPlan,
    FrozenPolicies,
    Picks,
    final_test,
    frozen_from,
    judge,
    overall,
)
from browserpool.evaluation.splits import Splits, load_yaml

ROOT = Path(__file__).parents[2]
CONFIGS = ROOT / "configs"
REAL = CONFIGS / "final-test.yaml"

BLANK = Row(
    phase="tune", scenario="a", seed=1, policy="cold", settings="{}", run_id="r",
    trace_sha256="t", offered=1000, eligible_1s=1000, ready_within_1s=100,
    eligible_deadline=1000, ready_by_deadline=1000, warm_hits=0, ready=1000, rejected=0,
    canceled=0, timeout=0, censored=0, p50_ready_s=None, p95_ready_s=1.5, p99_ready_s=2.0,
    idle_seconds=0.0, busy_seconds=0.0, launches=0, boot_failures=0, peak_resident=0,
    cost_usd=100.0,
)  # fmt: skip


def row(policy: str, settings: dict[str, Any], cost: float, ready: int, **more: Any) -> Row:
    text = json.dumps(settings, sort_keys=True)
    return replace(
        BLANK, policy=policy, settings=text, cost_usd=cost, ready_within_1s=ready, **more
    )


def test_rows_survive_saving(tmp_path: Path) -> None:
    rows = [BLANK, row("fixed", {"target": 2}, 12.5, 990)]
    write_rows(tmp_path / "r.csv", rows)
    assert read_rows(tmp_path / "r.csv") == rows


def test_freezing_ignores_evaluation_rows_and_prefers_settings_that_travel() -> None:
    point = {"model": "constant", "safety": 1.0}
    rows = [
        r
        for scenario, needed in (("a", 2), ("b", 5))
        for r in (
            row("cold", {}, 100, 100, scenario=scenario),
            *(
                row("fixed", {"target": t}, 100 + t, 995 if t >= needed else 900, scenario=scenario)
                for t in (2, 5, 9)
            ),
            row("predictive_point", point, 103, 995, scenario=scenario),
            # Cheaper and better, but seen only when evaluating.
            row("fixed", {"target": 1}, 1, 1000, scenario=scenario, phase="evaluate"),
        )
    ]
    # A scenario that nothing can serve must not decide what transfers.
    rows += [
        row("cold", {}, 100, 100, scenario="c"),
        row("fixed", {"target": 9}, 100, 500, scenario="c"),
        row("fixed", {"target": 2}, 100, 100, scenario="c"),
        row("predictive_point", point, 100, 100, scenario="c"),
    ]
    frozen = frozen_from(rows, Targets(), "source")
    assert frozen.scenarios["a"].policies["fixed"] == {"target": 2}
    assert frozen.scenarios["b"].policies["fixed"] == {"target": 5}
    assert not frozen.scenarios["c"].met_targets
    assert frozen.transfer.policies["fixed"] == {"target": 5}
    assert (frozen.transfer.conventional, frozen.transfer.predictive) == (
        "fixed",
        "predictive_point",
    )


def plan(**changes: Any) -> FinalPlan:
    return FinalPlan.model_validate({**load_yaml(REAL), **changes})


def test_a_known_saving_is_recovered_at_equal_service() -> None:
    """The predictive policy costs 80% as much at any service, but was tuned to serve more."""
    picks = Picks(
        met_targets=True,
        conventional="fixed",
        predictive="predictive_point",
        policies={
            "cold": {},
            "fixed": {"target": 5},
            "predictive_point": {"model": "constant", "safety": 2},
        },
    )
    rows = []
    for seed in range(1, 11):
        size = 10 + seed / 10
        point = {"model": "constant"}
        rows += [
            row("cold", {}, 100, 100, seed=seed, phase="frozen"),
            row("fixed", {"target": 5}, 100 + size, 990, seed=seed, phase="frozen"),
            row("predictive_point", {**point, "safety": 2}, 100 + 1.2 * size, 999, seed=seed,
                phase="frozen"),
            row("fixed", {"target": 5}, 100 + size, 990, seed=seed, phase="ladder"),
            row("fixed", {"target": 2}, 100 + size / 2, 900, seed=seed, phase="ladder"),
            row("predictive_point", {**point, "safety": 1}, 100 + 0.8 * size, 990, seed=seed,
                phase="ladder"),
            row("predictive_point", {**point, "safety": 0}, 100 + 0.4 * size, 900, seed=seed,
                phase="ladder"),
        ]  # fmt: skip
    outcome = judge(plan(), picks, rows, "a")
    assert outcome.chosen.mean == pytest.approx(0.2)
    assert outcome.equal is not None
    assert outcome.equal.mean == pytest.approx(-0.2)
    assert outcome.claim == "cheaper only at equal service"
    assert outcome.total_change > 0
    assert overall([outcome, outcome], 0.95).mean == pytest.approx(0.2)
    # A primary scenario gets a wider interval from the same data.
    noisy = [replace(r, cost_usd=r.cost_usd + 0.1 * (r.seed % 3)) if r.policy == "fixed" else r
             for r in rows]  # fmt: skip
    usual = judge(plan(), picks, noisy, "a").chosen
    first = judge(plan(primary=["a", "b", "c"]), picks, noisy, "a").chosen
    assert first.high - first.low > usual.high - usual.low
    # On a seed where the conventional policy cannot reach the target, both are compared at the
    # service it gave: here 95%, which the predictive policy matches at 80% of the cost.
    hard = [
        replace(r, ready_within_1s=950)
        if r.seed == 3 and r.settings == '{"target": 5}'
        else replace(r, ready_within_1s=950)
        if r.seed == 3 and r.settings == '{"model": "constant", "safety": 1}'
        else r
        for r in rows
    ]
    result = judge(plan(), picks, hard, "a")
    assert result.own_level_seeds == 1
    assert result.equal_changes == pytest.approx([-0.2] * 10)
    # If the predictive policy cannot match it either, nothing is claimed.
    short = [r for r in hard if not (r.seed == 3 and '"safety": 1' in r.settings)]
    assert judge(plan(), picks, short, "a").claim.startswith("not settled")


@pytest.fixture
def tiny(tmp_path: Path) -> Path:
    """The real runner on two hours of demand, with its own pretend held-out data."""
    for name in ("w01-stationary", "w02-seasonal"):
        text = (CONFIGS / "scenarios" / f"{name}.yaml").read_text()
        (tmp_path / f"{name}.yaml").write_text(text)
    splits = {
        **load_yaml(CONFIGS / "splits.yaml"),
        "test_seeds": [901, 902],
        "unseen_family_seeds": [903, 904],
        "test_days": [45, 45.02],
    }
    settings = {"model": "seasonal_naive", "safety": 1.0}
    picks = {
        "met_targets": True,
        "conventional": "scheduled",
        "predictive": "predictive_point",
        "policies": {
            "cold": {},
            "scheduled": {"quantile": 0.95, "scale": 1.0},
            "predictive_point": settings,
        },
    }
    sample = {"unseen_scenario": "w02-seasonal.yaml"}
    content = {
        **load_yaml(REAL),
        "scenarios": ["w01-stationary.yaml"],
        "primary": ["w01-stationary"],
        "held_out": {**sample, "seeds": [901, 902], "unseen_seeds": [903, 904],
                     "days": [45, 45.02], "timetable_days": [17, 45]},
        "rehearsal": {**sample, "seeds": [31, 37], "unseen_seeds": [31, 37],
                      "days": [34, 34.02], "timetable_days": [6, 34]},
        "ladders": {"scheduled": {"scale": [0.2, 3]}, "predictive_point": {"safety": [0, 6]}},
    }  # fmt: skip
    frozen = {"source": "s", "scenarios": {"w01-stationary": picks}, "transfer": picks}
    for name, value in (
        ("splits.yaml", splits),
        ("final-policies.yaml", frozen),
        ("final-test.yaml", content),
        ("forecast-settings.yaml", load_yaml(CONFIGS / "forecast-settings.yaml")),
    ):
        (tmp_path / name).write_text(yaml.safe_dump(value))
    return tmp_path


def test_rehearsal_then_one_opening(tiny: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config, output, record = tiny / "final-test.yaml", tiny / "out", tiny / "held-out-openings.json"
    rehearsal = final_test(config, output / "final", 1)
    assert not record.exists()
    assert "not evidence" in (rehearsal / "report.md").read_text()
    assert {r.seed for r in read_rows(rehearsal / "results.csv")} == {31, 37}

    arguments = ["final-test", "--config", str(config), "--output", str(output / "final"),
                 "--workers", "1", "--open-held-out"]  # fmt: skip
    result = CliRunner().invoke(app, arguments)
    assert result.exit_code == 0, result.output
    assert "Final test on held-out data" in result.output
    (folder,) = (output / "final").glob("*held-out*")
    first = (folder / "results.csv").read_bytes()
    assert {r.seed for r in read_rows(folder / "results.csv")} == {901, 902, 903, 904}

    # The same plan may be repeated, and gives the same bytes; every opening is recorded.
    assert final_test(config, output / "final", 1, open_held_out=True) == folder
    assert (folder / "results.csv").read_bytes() == first
    assert len(json.loads(record.read_text())) == 2

    # A changed plan may not look again.
    config.write_text(config.read_text().replace("savings_goal: 0.15", "savings_goal: 0.1"))
    monkeypatch.setattr(final, "run_all", lambda *_: pytest.fail("held-out data was read"))
    monkeypatch.setattr(final, "prepare_tapes", lambda *_: pytest.fail("held-out data was read"))
    with pytest.raises(ValueError, match="already opened"):
        final_test(config, output / "final", 1, open_held_out=True)


@pytest.mark.parametrize(
    ("section", "field", "value", "message"),
    [
        ("rehearsal", "seeds", [31, 901], "held out"),
        ("rehearsal", "days", [40, 46], "held out"),
        ("held_out", "seeds", [901, 905], "exactly"),
    ],
)
def test_plans_that_touch_the_wrong_data_are_refused(
    tiny: Path, section: str, field: str, value: list[int], message: str
) -> None:
    config = tiny / "final-test.yaml"
    content = load_yaml(config)
    content[section][field] = value
    config.write_text(yaml.safe_dump(content))
    with pytest.raises(ValueError, match=message):
        final_test(config, tiny / "out", 1)


def test_the_real_plan_is_complete() -> None:
    real, splits = plan(), Splits.model_validate(load_yaml(CONFIGS / "splits.yaml"))
    frozen = FrozenPolicies.model_validate(load_yaml(CONFIGS / real.policies))
    names = {load_scenario(CONFIGS / name).scenario_id for name in real.scenarios}
    assert names == set(frozen.scenarios)
    assert len(names) == 14
    assert set(real.primary) <= names
    assert real.held_out.seeds == splits.test_seeds
    assert real.held_out.unseen_seeds == splits.unseen_family_seeds
    assert real.held_out.days == splits.test_days
    for sample in (real.held_out, real.rehearsal):
        # Both get the 28 days just before the test, as the daily-retrained models do.
        assert sample.timetable_days == (sample.days[0] - 28, sample.days[0])
        assert load_scenario(CONFIGS / sample.unseen_scenario).scenario_id not in names
    for picks in (*frozen.scenarios.values(), frozen.transfer):
        if picks.met_targets:
            assert {picks.conventional, picks.predictive} <= set(real.ladders)
