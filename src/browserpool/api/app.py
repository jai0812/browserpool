"""HTTP routes. They accept typed options only: no paths, addresses or commands."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from enum import StrEnum
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.middleware.trustedhost import TrustedHostMiddleware

from browserpool.api.jobs import Job, Jobs, KeyReusedError, QueueFullError, RunSpec
from browserpool.evaluation.splits import Splits, load_yaml


class Artifact(StrEnum):
    SUMMARY = "summary.json"
    MANIFEST = "manifest.json"
    ENVIRONMENT = "environment.json"
    REQUESTS = "requests.parquet"
    DECISIONS = "decisions.json"


def local_jobs(root: Path) -> Jobs:
    """Allow the development scenarios of this project folder."""
    configs = root / "configs"
    return Jobs(
        {path.stem: path.resolve() for path in sorted((configs / "scenarios").glob("*.yaml"))},
        Splits.model_validate(load_yaml(configs / "splits.yaml")),
        configs / "forecast-settings.yaml",
        root / "artifacts" / "api",
        root / "artifacts" / "tapes",
    )


def create_app(jobs: Jobs) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        jobs.start()
        yield
        jobs.close()

    # The interactive pages would load scripts from the internet, so they are off.
    app = FastAPI(title="BrowserPool", lifespan=lifespan, docs_url=None, redoc_url=None)
    # A website open in the user's browser must not be able to reach this service by name.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    def find(run_id: str) -> Job:
        job = jobs.get(run_id)
        if job is None:
            raise HTTPException(404, "no such run")
        return job

    def saved(run_id: str, name: Artifact) -> FileResponse:
        job = find(run_id)
        if job.folder is None:
            raise HTTPException(409, f"the run is {job.state}, so it has no results")
        path = job.folder / name.value
        if not path.is_file():
            raise HTTPException(404, "this run has no such file")
        return FileResponse(path)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz() -> dict[str, str]:
        if not jobs.ready:
            raise HTTPException(503, "the worker is not running")
        return {"status": "ready"}

    @app.get("/v1/scenarios")
    def scenarios() -> list[str]:
        return list(jobs.scenarios)

    @app.post("/v1/runs", status_code=202)
    def submit(
        spec: RunSpec, idempotency_key: Annotated[str | None, Header(max_length=100)] = None
    ) -> dict[str, object]:
        try:
            return jobs.submit(spec, idempotency_key).describe()
        except KeyReusedError as error:
            raise HTTPException(409, str(error)) from None
        except QueueFullError as error:
            raise HTTPException(429, str(error)) from None
        except ValueError as error:
            raise HTTPException(422, str(error)) from None

    @app.get("/v1/runs/{run_id}")
    def status(run_id: str) -> dict[str, object]:
        return find(run_id).describe()

    @app.delete("/v1/runs/{run_id}", status_code=202)
    def cancel(run_id: str) -> dict[str, object]:
        job = find(run_id)
        jobs.cancel(job)
        return job.describe()

    @app.get("/v1/runs/{run_id}/summary")
    def summary(run_id: str) -> FileResponse:
        return saved(run_id, Artifact.SUMMARY)

    @app.get("/v1/runs/{run_id}/artifacts/{name}")
    def artifact(run_id: str, name: Artifact) -> FileResponse:
        return saved(run_id, name)

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(jobs.metrics.registry), media_type=CONTENT_TYPE_LATEST)

    return app
