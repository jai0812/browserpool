"""Replay one week for every fixed number of spares, for the website's challenge.

Development data only (seed 31, days 28 to 35). The two autoscalers use the settings that
were frozen in Phase 4.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import yaml

from browserpool.controller.specs import POLICY_SPEC
from browserpool.evaluation.runs import RunRequest, execute

ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = ("w04-random-pulses", "w02-seasonal", "w03-scheduled-batches", "w14-combined")
MOST = 40
SEED, DAYS = 31, (28.0, 35.0)


def replay(job: tuple[str, dict[str, Any]]) -> dict[str, float]:
    scenario, policy = job
    run = execute(
        RunRequest(
            ROOT / "configs" / "scenarios" / f"{scenario}.yaml",
            SEED,
            DAYS,
            (0, 28),
            POLICY_SPEC.validate_python(policy),
            ROOT / "configs" / "forecast-settings.yaml",
            ROOT / "artifacts" / "tapes",
        )
    )
    share = run.summary.share_within_1s
    assert share is not None  # noqa: S101 - every scenario has requests
    return {"fast": round(share, 5), "cost": round(run.summary.total_cost_usd, 2)}


def main() -> None:
    frozen = yaml.safe_load((ROOT / "configs" / "final-policies.yaml").read_text())["scenarios"]
    jobs: list[tuple[str, dict[str, Any]]] = []
    for name in SCENARIOS:
        jobs += [(name, {"kind": "fixed", "target": n}) for n in range(MOST + 1)]
        for role in ("conventional", "predictive"):
            kind = frozen[name][role]
            jobs.append((name, {"kind": kind, **frozen[name]["policies"][kind]}))
    with ProcessPoolExecutor(7) as pool:
        results = list(pool.map(replay, jobs))
    data = {}
    for i, name in enumerate(SCENARIOS):
        rows = results[i * (MOST + 3) : (i + 1) * (MOST + 3)]
        data[name] = {"fixed": rows[:-2], "conventional": rows[-2], "predictive": rows[-1]}
    content = {"seed": SEED, "days": DAYS, "scenarios": data}
    (ROOT / "website" / "challenge.json").write_text(json.dumps(content) + "\n")


if __name__ == "__main__":
    main()
