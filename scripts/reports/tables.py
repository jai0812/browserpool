"""Read numbers out of the project's published Markdown result tables."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "docs" / "results"
NAMES = {
    "w01-stationary": "Constant demand",
    "w02-seasonal": "Daily cycles",
    "w03-scheduled-batches": "Scheduled batches",
    "w04-random-pulses": "Random surges",
    "w05-step-change": "Lasting jump",
    "w06-clustered-bursts": "Clustered bursts",
    "w07-long-sessions": "Long sessions",
    "w08-mixed-profiles": "Two browser sizes",
    "w09-dwell-shift": "Sessions get longer",
    "w10-quiet-hours": "Quiet nights",
    "w11-slow-failing-boots": "Slow, failing starts",
    "w12-capacity-cap": "Above capacity",
    "w13-telemetry-defects": "Delayed metrics",
    "w14-combined": "Combined effects",
    "w15-unseen": "New pattern",
}


def cells(row: str) -> list[str]:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def tables(path: Path, heading: str) -> list[list[dict[str, str]]]:
    """Return every table in the section whose heading starts with the given words."""
    found: list[list[dict[str, str]]] = []
    inside = False
    header: list[str] = []
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            inside = line[3:].startswith(heading)
        if not line.startswith("|"):
            header = []
        elif inside and not header:
            header = cells(line)
            # Repeated column names, such as "Within 1 s", get a number.
            header = [n if n not in header[:i] else f"{n} 2" for i, n in enumerate(header)]
            found.append([])
        elif inside and not set(line) <= set("|-: "):
            found[-1].append(dict(zip(header, cells(line), strict=True)))
    if not found:
        raise ValueError(f"no table under {heading!r} in {path.name}")
    return found


def percents(text: str) -> list[float]:
    """Return the numbers written as percentages, in order: value, low, high."""
    return [float(n) for n in re.findall(r"([+-]?\d+(?:\.\d+)?)%", text)]
