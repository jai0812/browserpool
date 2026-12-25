"""Run the browser measurement and save it with everything needed to judge it."""

import json
import platform
import subprocess
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

from browserpool.adapters.fixture import fixture_page
from browserpool.adapters.measure import Session, measure, summarize
from browserpool.evaluation.files import write_json

LABELS = {
    "wait_s": "Request to page ready",
    "start_s": "Start and connect to the process",
    "page_s": "Load the test page",
    "close_s": "Stop all of its processes",
}


def _hardware() -> str:
    if platform.system() != "Darwin":
        return platform.machine()
    query = ["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"]
    result = subprocess.run(query, capture_output=True, text=True, check=True)  # noqa: S603
    return result.stdout.strip()


def render(record: dict[str, Any]) -> str:
    summary, about = record["summary"], record["environment"]
    lines = [
        "# Cold and prewarmed browser starts",
        "",
        f"Measured locally on {about['measured_on']} with Chrome {about['browser']} on "
        f"{about['hardware']}. Headless, one browser at a time. This is not a measurement of "
        "any cloud service.",
        "",
        "| Step | Condition | Median | 5th to 95th percentile | Slowest |",
        "|---|---|---|---|---|",
    ]
    for key, label in LABELS.items():
        for condition in ("cold", "prewarmed"):
            row = summary[condition][key]
            lines.append(
                f"| {label} | {condition} | {row['median']:.3f} s | "
                f"{row['p5']:.3f} to {row['p95']:.3f} s | {row['max']:.3f} s |"
            )
    lines += ["", "| Condition | Sessions | Ready within 1 s |", "|---|---|---|"]
    for condition in ("cold", "prewarmed"):
        row = summary[condition]
        lines.append(f"| {condition} | {row['sessions']} | {row['within_1s']} |")
    lines += [
        "",
        "A prewarmed browser also has to start, but before the request arrives. Every browser "
        "had its own process and empty profile, served one request and was then destroyed.",
        "",
    ]
    return "\n".join(lines)


def run_demo(output: Path, repetitions: int) -> Path:
    from browserpool.adapters.chrome import chrome

    with fixture_page() as url, chrome() as factory:
        sessions: list[Session] = measure(factory, url, repetitions)
        browser = factory.version
    now = datetime.now(UTC)
    record = {
        "kind": "measured locally",
        "environment": {
            "measured_on": now.date().isoformat(),
            "browser": browser,
            "playwright": version("playwright"),
            "hardware": _hardware(),
            "system": f"{platform.system()} {platform.release()}",
        },
        "summary": summarize(sessions),
        "sessions": [asdict(s) for s in sessions],
    }
    folder = output / f"browser-{now:%Y%m%dT%H%M%SZ}"
    folder.mkdir(parents=True)
    write_json(folder / "measurements.json", json.loads(json.dumps(record)))
    (folder / "report.md").write_text(render(record))
    return folder
