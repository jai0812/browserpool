"""Copy the project for publication, leaving out private planning files."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

from scripts.reports.tables import ROOT

PRIVATE = ("docs/PROJECT_SPEC.md", "docs/PHASE_0_PLAN.md", "AGENTS.md", "CLAUDE.md", ".claude/")
FORBIDDEN = re.compile(
    rb"/Users/\w|[\w.+-]+@(?:gmail|icloud|outlook)\.|-----BEGIN [A-Z ]*PRIVATE KEY|"
    rb"\b(?:ghp|gho|sk-ant|AKIA)[_A-Za-z0-9-]{8,}"
)


def files() -> list[str]:
    command = ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"]
    done = subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True)  # noqa: S603
    listed = done.stdout
    names = sorted(set(filter(None, listed.split("\0"))))
    return [n for n in names if not n.startswith(PRIVATE) and (ROOT / n).is_file()]


def export(target: Path) -> int:
    if target.exists() and any(p.name != ".git" for p in target.iterdir()):
        raise SystemExit(f"{target} is not empty")
    names = files()
    for name in names:
        if FORBIDDEN.search((ROOT / name).read_bytes()):
            raise SystemExit(f"{name} contains private information")
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, target / name)
    readme = target / "README.md"
    lines = readme.read_text().splitlines(keepends=True)
    readme.write_text("".join(line for line in lines if not any(p in line for p in PRIVATE)))
    return len(names)


if __name__ == "__main__":
    print(f"{export(Path(sys.argv[1]))} files copied")
