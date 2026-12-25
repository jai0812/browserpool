"""Compare cold and prewarmed starts of single-use browsers.

A cold request starts a new process and then loads the page. A prewarmed request finds a
process that was started for it earlier. Every browser serves one request and is destroyed.
"""

import random
import tempfile
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, Protocol

import numpy as np

Condition = Literal["cold", "prewarmed"]
FAST_S = 1.0


class Browser(Protocol):
    def visit(self, url: str) -> None:
        """Load the page and return once it is ready."""
        ...

    def close(self) -> None: ...


class Factory(Protocol):
    def create(self, folder: Path) -> Browser:
        """Start a new browser process with this empty profile folder."""
        ...


@dataclass(frozen=True, slots=True)
class Session:
    condition: Condition
    start_s: float
    """Starting the process and connecting to it."""
    page_s: float
    """Loading the test page until it is ready."""
    wait_s: float
    """What the request waited for: both steps when cold, only the page when prewarmed."""
    close_s: float


def serve_one(
    factory: Factory, url: str, condition: Condition, idle_s: float, workspace: Path | None = None
) -> Session:
    """Start, use once and destroy one browser, whatever happens."""
    with tempfile.TemporaryDirectory(
        prefix="browserpool-", dir=workspace, ignore_cleanup_errors=True
    ) as folder:
        begin = time.perf_counter()
        browser = factory.create(Path(folder))
        started = time.perf_counter()
        try:
            if condition == "prewarmed":
                time.sleep(idle_s)
            asked = time.perf_counter()
            browser.visit(url)
            ready = time.perf_counter()
        finally:
            closing = time.perf_counter()
            browser.close()
            closed = time.perf_counter()
    start_s, page_s = started - begin, ready - asked
    wait_s = page_s + (start_s if condition == "cold" else 0.0)
    return Session(condition, start_s, page_s, wait_s, closed - closing)


def measure(
    factory: Factory,
    url: str,
    repetitions: int,
    *,
    discard: int = 3,
    idle_s: float = 1.0,
    seed: int = 1,
    workspace: Path | None = None,
) -> list[Session]:
    """Measure pairs in random order, one browser at a time.

    The first few browsers only bring Chrome into the disk cache and are not kept.
    """
    for _ in range(discard):
        serve_one(factory, url, "cold", 0.0, workspace)
    order = random.Random(seed)  # noqa: S311 - not used for security
    sessions = []
    for _ in range(repetitions):
        pair: list[Condition] = ["cold", "prewarmed"]
        order.shuffle(pair)
        sessions += [serve_one(factory, url, c, idle_s, workspace) for c in pair]
    return sessions


def describe(values: Sequence[float]) -> dict[str, float]:
    low, median, high = np.quantile(values, (0.05, 0.5, 0.95))
    return {"p5": float(low), "median": float(median), "p95": float(high), "max": max(values)}


def summarize(sessions: Sequence[Session]) -> dict[str, dict[str, object]]:
    result: dict[str, dict[str, object]] = {}
    for condition in ("cold", "prewarmed"):
        rows = [asdict(s) for s in sessions if s.condition == condition]
        result[condition] = {
            "sessions": len(rows),
            "within_1s": sum(r["wait_s"] <= FAST_S for r in rows),
            **{
                k: describe([r[k] for r in rows])
                for k in ("wait_s", "start_s", "page_s", "close_s")
            },
        }
    return result
