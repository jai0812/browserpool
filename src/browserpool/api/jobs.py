"""One worker, a short queue, and records of recent runs."""

import queue
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import Field

from browserpool.api.metrics import Metrics, RunCanceledError, RunWatcher
from browserpool.config import US, Config
from browserpool.controller.specs import PolicySpec
from browserpool.evaluation.runs import Run, RunRequest, Watcher, execute, save_failure, save_run
from browserpool.evaluation.splits import Splits

State = Literal["queued", "running", "succeeded", "failed", "canceled"]
FINISHED = ("succeeded", "failed", "canceled")
QUEUE_SIZE = 4
KEPT = 50


class RunSpec(Config):
    """A simulation that a client may ask for."""

    scenario: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,60}$")]
    policy: PolicySpec
    seed: int = 31
    start_day: Annotated[int, Field(ge=28)] = 28
    hours: Annotated[float, Field(gt=0, le=24)] = 1
    pace: Annotated[float, Field(ge=1, le=100_000)] | None = None
    """Simulated seconds per real second. Leave out to run at full speed."""

    @property
    def days(self) -> tuple[float, float]:
        return self.start_day, self.start_day + self.hours / 24


class QueueFullError(RuntimeError):
    """Too many runs are waiting."""


class KeyReusedError(RuntimeError):
    """An idempotency key came back with a different request."""


@dataclass(slots=True)
class Job:
    spec: RunSpec
    id: str = field(default_factory=lambda: uuid4().hex)
    state: State = "queued"
    folder: Path | None = None
    error: str | None = None
    watcher: RunWatcher | None = None
    stop: threading.Event = field(default_factory=threading.Event)

    def describe(self) -> dict[str, object]:
        done = 1.0 if self.state == "succeeded" else 0.0
        if self.watcher is not None and self.state != "succeeded":
            done = min(self.watcher.progress_us / US / (self.spec.hours * 3600), 1.0)
        return {
            "id": self.id,
            "kind": "simulated",
            "state": self.state,
            "progress": round(done, 4),
            "error": self.error,
            "request": self.spec.model_dump(mode="json"),
        }


Execute = Callable[[RunRequest, Watcher | None], Run]


class Jobs:
    def __init__(
        self,
        scenarios: dict[str, Path],
        splits: Splits,
        forecast_settings: Path,
        output: Path,
        tape_cache: Path,
        run: Execute = execute,
    ) -> None:
        self.scenarios = scenarios
        self.metrics = Metrics()
        self._splits = splits
        self._settings = forecast_settings
        self._output = output
        self._tapes = tape_cache
        self._execute = run
        self._jobs: dict[str, Job] = {}
        self._keys: dict[str, str] = {}
        self._queue: queue.Queue[Job | None] = queue.Queue(QUEUE_SIZE + 1)
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._work, name="runs", daemon=True)

    @property
    def ready(self) -> bool:
        return self._thread.is_alive()

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        """Cancel everything and wait for the worker to end."""
        with self._lock:
            for job in self._jobs.values():
                job.stop.set()
        self._queue.put(None)
        self._thread.join()

    def submit(self, spec: RunSpec, key: str | None) -> Job:
        if spec.scenario not in self.scenarios:
            raise ValueError(f"unknown scenario; choose from {', '.join(self.scenarios)}")
        self._splits.refuse_held_out([spec.seed], spec.days)
        with self._lock:
            if key is not None and (known := self._keys.get(key)) in self._jobs:
                job = self._jobs[known]
                if job.spec != spec:
                    raise KeyReusedError("this key was used for a different request")
                return job
            if sum(j.state == "queued" for j in self._jobs.values()) >= QUEUE_SIZE:
                raise QueueFullError("too many runs are waiting; try again later")
            job = Job(spec)
            self._jobs[job.id] = job
            if key is not None:
                self._keys[key] = job.id
            self._forget_old()
            self._queue.put_nowait(job)
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def cancel(self, job: Job) -> None:
        with self._lock:
            job.stop.set()
            if job.state == "queued":
                job.state = "canceled"

    def _forget_old(self) -> None:
        finished = [j.id for j in self._jobs.values() if j.state in FINISHED]
        for old in finished[: max(len(finished) - KEPT, 0)]:
            del self._jobs[old]
        self._keys = {k: v for k, v in self._keys.items() if v in self._jobs}

    def _work(self) -> None:
        while (job := self._queue.get()) is not None:
            with self._lock:
                if job.stop.is_set():
                    job.state = "canceled"
                    continue
                job.state = "running"
            self._run(job)

    def _run(self, job: Job) -> None:
        spec = job.spec
        watcher = RunWatcher(self.metrics, spec.scenario, spec.policy.kind, spec.pace, job.stop)
        job.watcher = watcher
        request = RunRequest(
            self.scenarios[spec.scenario],
            spec.seed,
            spec.days,
            self._splits.train_days,
            spec.policy,
            self._settings,
            self._tapes,
        )
        run = None
        try:
            run = self._execute(request, watcher)
            job.folder = save_run(run, self._output)
            job.state = "succeeded"
        except RunCanceledError:
            job.state = "canceled"
        except Exception as error:
            save_failure(self._output, spec.model_dump(mode="json"), error)
            job.error = f"{type(error).__name__}; details are in the output folder"
            job.state = "failed"
        finally:
            watcher.finish(run.result if run else None)
