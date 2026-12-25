"""T91-T98 and T115-T120 where they apply: the local API and its metrics."""

import threading
import time
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from browserpool.api import jobs as jobs_module
from browserpool.api.app import create_app
from browserpool.api.jobs import Jobs
from browserpool.api.metrics import Metrics, RunWatcher
from browserpool.controller.specs import POLICY_SPEC
from browserpool.evaluation.runs import Run, RunRequest, Watcher, execute
from browserpool.evaluation.splits import Splits, load_yaml

ROOT = Path(__file__).parents[2]
CONFIGS = ROOT / "configs"
BODY = {"scenario": "w02-seasonal", "policy": {"kind": "fixed", "target": 5}, "hours": 1}
PREDICTIVE = {"kind": "predictive_point", "model": "seasonal_naive", "safety": 1}


def make_jobs(output: Path, **changes: Any) -> Jobs:
    names = ("w02-seasonal", "w08-mixed-profiles", "w11-slow-failing-boots")
    return Jobs(
        {n: CONFIGS / "scenarios" / f"{n}.yaml" for n in names},
        Splits.model_validate(load_yaml(CONFIGS / "splits.yaml")),
        CONFIGS / "forecast-settings.yaml",
        output,
        output / "tapes",
        **changes,
    )


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    with TestClient(create_app(make_jobs(tmp_path)), base_url="http://127.0.0.1") as c:
        yield c


def finish(client: TestClient, run_id: str) -> dict[str, Any]:
    for _ in range(600):
        job: dict[str, Any] = client.get(f"/v1/runs/{run_id}").json()
        if job["state"] not in ("queued", "running"):
            return job
        time.sleep(0.05)
    raise AssertionError("the run did not finish")


def values(client: TestClient) -> dict[str, float]:
    lines = client.get("/metrics").text.splitlines()
    return {k: float(v) for k, v in (x.rsplit(" ", 1) for x in lines if not x.startswith("#"))}


def test_health_and_readiness(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").status_code == 200


def test_a_run_goes_from_request_to_results(client: TestClient) -> None:
    accepted = client.post("/v1/runs", json=BODY)
    assert accepted.status_code == 202
    run_id = accepted.json()["id"]
    job = finish(client, run_id)
    assert (job["state"], job["progress"], job["kind"]) == ("succeeded", 1.0, "simulated")
    summary = client.get(f"/v1/runs/{run_id}/summary").json()
    assert summary["offered"] > 0
    assert client.get(f"/v1/runs/{run_id}/artifacts/manifest.json").json()["seed"] == 31
    assert client.get(f"/v1/runs/{run_id}/artifacts/decisions.json").status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"scenario": "../../etc/passwd"},
        {"scenario": "w15-unseen"},
        {"scenario": "http://example.com"},
        {"policy": {"kind": "shell"}},
        {"policy": {"kind": "fixed", "target": -1}},
        {"seed": 101},
        {"start_day": 45},
        {"start_day": 44, "hours": 24.5},
        {"hours": 0},
        {"pace": 0},
        {"output": "elsewhere"},
    ],
)
def test_bad_or_held_out_requests_are_refused(client: TestClient, change: dict[str, Any]) -> None:
    assert client.post("/v1/runs", json={**BODY, **change}).status_code == 422


@pytest.mark.parametrize("name", ["../manifest.json", "..%2f..%2fsplits.yaml", "failure.json", "x"])
def test_only_known_files_are_served(client: TestClient, name: str) -> None:
    run_id = client.post("/v1/runs", json=BODY).json()["id"]
    finish(client, run_id)
    assert client.get(f"/v1/runs/{run_id}/artifacts/{name}").status_code in (404, 422)


def test_other_websites_cannot_use_the_service(client: TestClient) -> None:
    assert client.get("/healthz", headers={"Host": "evil.example"}).status_code == 400
    plain = client.post("/v1/runs", content="{}", headers={"Content-Type": "text/plain"})
    assert plain.status_code == 422
    assert client.get("/docs").status_code == 404


def test_repeated_keys_start_one_run(client: TestClient) -> None:
    headers = {"Idempotency-Key": "a"}
    first = client.post("/v1/runs", json=BODY, headers=headers).json()["id"]
    assert client.post("/v1/runs", json=BODY, headers=headers).json()["id"] == first
    other = client.post("/v1/runs", json={**BODY, "hours": 2}, headers=headers)
    assert other.status_code == 409


def test_queue_is_bounded_and_runs_can_be_canceled(client: TestClient) -> None:
    slow = {**BODY, "pace": 1}  # One simulated hour would take a real hour.
    ids = [client.post("/v1/runs", json=slow).json()["id"]]
    while client.get(f"/v1/runs/{ids[0]}").json()["state"] == "queued":
        time.sleep(0.01)
    for _ in range(jobs_module.QUEUE_SIZE):
        ids.append(client.post("/v1/runs", json=slow).json()["id"])
    assert client.post("/v1/runs", json=slow).status_code == 429
    assert client.get(f"/v1/runs/{ids[0]}/summary").status_code == 409
    for run_id in reversed(ids):
        assert client.delete(f"/v1/runs/{run_id}").status_code == 202
    assert {finish(client, i)["state"] for i in ids} == {"canceled"}
    assert client.delete("/v1/runs/nothing").status_code == 404


def test_closing_the_service_stops_a_run(tmp_path: Path) -> None:
    jobs = make_jobs(tmp_path)
    with TestClient(create_app(jobs), base_url="http://127.0.0.1") as client:
        run_id = client.post("/v1/runs", json={**BODY, "pace": 1}).json()["id"]
        while client.get(f"/v1/runs/{run_id}").json()["state"] == "queued":
            time.sleep(0.01)
    job = jobs.get(run_id)
    assert job is not None
    assert job.state == "canceled"
    assert not jobs.ready
    assert not list(tmp_path.glob("*/manifest.json"))
    assert "runs" not in {t.name for t in threading.enumerate()}


def test_failures_are_reported_without_details(tmp_path: Path) -> None:
    def broken(request: RunRequest, watcher: Watcher | None) -> Run:
        raise RuntimeError(f"secret {Path.home()}")

    jobs = make_jobs(tmp_path, run=broken)
    with TestClient(create_app(jobs), base_url="http://127.0.0.1") as client:
        job = finish(client, client.post("/v1/runs", json=BODY).json()["id"])
        assert job["state"] == "failed"
        assert "secret" not in str(job)
        # The worker survives and still accepts work.
        assert client.get("/readyz").status_code == 200


@pytest.mark.parametrize("name", ["w08-mixed-profiles", "w11-slow-failing-boots"])
def test_watching_changes_nothing_and_metrics_match_the_results(name: str) -> None:
    request = RunRequest(
        CONFIGS / "scenarios" / f"{name}.yaml",
        31,
        (28, 28.25),
        (0, 28),
        POLICY_SPEC.validate_python(PREDICTIVE),
        CONFIGS / "forecast-settings.yaml",
    )
    plain = execute(request)
    metrics = Metrics()
    watcher = RunWatcher(metrics, name, "predictive_point", None, threading.Event())
    watched = execute(request, watcher)
    watcher.finish(watched.result)
    assert asdict(plain.summary) == asdict(watched.summary)
    assert plain.run_id == watched.run_id

    samples = [s for family in metrics.registry.collect() for s in family.samples]

    def total(sample: str, **labels: str) -> float:
        return sum(
            s.value
            for s in samples
            if s.name == f"browserpool_{sample}" and labels.items() <= s.labels.items()
        )

    summary = plain.summary
    for outcome, count in summary.dispositions.items():
        assert total("requests_total", outcome=outcome) == count
    assert total("readiness_seconds_count") == summary.dispositions["ready"]
    assert total("launches_total") == summary.launches
    assert total("launches_total", reason="emergency") == plain.result.emergency_launches
    assert total("boot_failures_total") == plain.result.boot_failures
    assert total("cost_usd_total") == pytest.approx(summary.total_cost_usd, rel=1e-9)
    assert total("resident_instances") == 0
    assert total("run_active") == 0


def test_labels_stay_few_after_many_runs(client: TestClient) -> None:
    def series() -> set[str]:
        return {k for k in values(client) if "_created" not in k}

    finish(client, client.post("/v1/runs", json=BODY).json()["id"])
    first = series()
    for seed in (11, 17):
        finish(client, client.post("/v1/runs", json={**BODY, "seed": seed}).json()["id"])
    extra = series() - first
    assert all("requests_total" in name for name in extra), "only a new outcome may appear"
    assert len(first) < 80
