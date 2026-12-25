"""Matched comparisons need identical demand and identical luck."""

import ast
import random
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from builders import ScriptedPolicy

from browserpool.config import load_scenario
from browserpool.controller.cold import ColdStartPolicy
from browserpool.randomness import BLOCK_SIZE, LaunchDraws, stream
from browserpool.schemas import Decision, Disposition, Policy, Trace
from browserpool.simulator.audit import Auditor
from browserpool.simulator.engine import Engine, RunResult
from browserpool.traces.generate import generate
from browserpool.traces.store import checksum, load, save

ROOT = Path(__file__).parents[2]
SCENARIOS = sorted((ROOT / "configs" / "scenarios").glob("*.yaml"))


def same(first: RunResult, second: RunResult) -> bool:
    return (
        first.total == second.total
        and first.events == second.events
        and all(
            np.array_equal(getattr(first, name), getattr(second, name))
            for name in ("disposition", "outcome", "ready_us", "ended_us", "instance")
        )
    )


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.stem)
def test_scenarios_replay_identically_and_obey_every_rule(path: Path, tmp_path: Path) -> None:
    scenario = load_scenario(path)
    scenario = scenario.model_copy(
        update={"trace": scenario.trace.model_copy(update={"horizon_days": 0.7})}
    )
    trace = generate(scenario, 11)
    before = checksum(trace)
    # Pool sizes swing, so launches, retirements and idle expiry all happen.
    script = {
        t * 15.0: Decision(launch=8 * (t % 40 == 0), retire=3 * (t % 40 == 20))
        for t in range(0, 4000, 20)
    }

    def replay(source: Trace, policy: Policy, audit: bool = False) -> RunResult:
        on_event = Auditor() if audit else None
        return Engine(source, scenario.simulator, policy, on_event=on_event).run()

    saved = load(save(trace, scenario, tmp_path))
    first = replay(trace, ScriptedPolicy(script), audit=True)
    assert same(first, replay(saved, ScriptedPolicy(script)))
    assert not same(first, replay(trace, ColdStartPolicy()))
    assert checksum(trace) == before
    assert not np.any(first.disposition == Disposition.PENDING)


def test_t79_draws_depend_only_on_profile_and_launch_ordinal() -> None:
    profile = load_scenario(SCENARIOS[0]).simulator.profiles["standard"]

    def draws(name: str = "standard", seed: int = 1) -> LaunchDraws:
        return LaunchDraws(seed, name, profile.boot, profile.teardown)

    far = BLOCK_SIZE + 5
    late_first = draws()
    late = late_first.get(far)
    in_order = draws()
    assert [in_order.get(i) for i in range(far + 1)][far] == late
    assert draws("heavy").get(0) != draws().get(0)
    assert draws(seed=2).get(0) != draws().get(0)


def test_t78_global_random_state_is_neither_used_nor_changed() -> None:
    scenario = load_scenario(SCENARIOS[3])
    scenario = scenario.model_copy(
        update={"trace": scenario.trace.model_copy(update={"horizon_days": 0.1})}
    )
    first = generate(scenario, 1)
    random.seed(99)
    state = random.getstate()
    second = generate(scenario, 1)
    Engine(second, scenario.simulator, ColdStartPolicy()).run()
    assert random.getstate() == state
    assert checksum(first) == checksum(second)


def test_streams_are_unrelated() -> None:
    purposes = [
        stream(1, "a").random(5000),
        stream(1, "b").random(5000),
        stream(2, "a").random(5000),
    ]
    for first, second in pairwise([*purposes, purposes[0]]):
        assert abs(np.corrcoef(first, second)[0, 1]) < 0.06  # About four standard errors.


def test_a_trace_can_be_replayed_with_other_platform_luck() -> None:
    scenario = load_scenario(SCENARIOS[0])
    scenario = scenario.model_copy(
        update={"trace": scenario.trace.model_copy(update={"horizon_days": 0.1})}
    )
    trace = generate(scenario, 1)
    first = Engine(trace, scenario.simulator, ColdStartPolicy()).run()
    relabeled = Engine(replace(trace, seed=2), scenario.simulator, ColdStartPolicy(), seed=1).run()
    assert same(first, relabeled)
    other = Engine(trace, scenario.simulator, ColdStartPolicy(), seed=2).run()
    assert not same(first, other)


LAYERS = {
    "config": set(),
    "schemas": set(),
    "randomness": {"config"},
    "traces": {"config", "schemas", "randomness"},
    "simulator": {"config", "schemas", "randomness"},
    "controller": {"config", "schemas"},
    "forecasting": {"config", "schemas", "traces"},
    "evaluation": {
        "config",
        "schemas",
        "randomness",
        "traces",
        "simulator",
        "controller",
        "forecasting",
    },
    "adapters": {"evaluation"},
    "api": {"config", "schemas", "controller", "simulator", "evaluation"},
    "cli": {"config", "controller", "evaluation", "traces", "adapters", "api"},
}


def test_components_import_only_what_their_contract_allows() -> None:
    package = ROOT / "src" / "browserpool"
    for file in package.rglob("*.py"):
        layer = file.relative_to(package).parts[0].removesuffix(".py")
        if layer == "__init__":
            continue
        for node in ast.walk(ast.parse(file.read_text())):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("browserpool."):
                used = (node.module or "").split(".")[1]
                assert used == layer or used in LAYERS[layer], f"{file.name} imports {used}"
