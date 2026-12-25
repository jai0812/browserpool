"""Code identity and safe file writing."""

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import browserpool


@lru_cache(maxsize=4)
def source_hash(parts: tuple[str, ...] = ("",)) -> str:
    """Identify the code, or the parts of it whose paths start with one of `parts`."""
    package = Path(browserpool.__file__).parent
    digest = hashlib.sha256()
    for file in sorted(package.rglob("*.py")):
        name = file.relative_to(package).as_posix()
        if name.startswith(parts):
            digest.update(name.encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()


def write_json(path: Path, content: Any) -> None:
    """Write atomically, so that a reader never sees half a file."""
    partial = path.with_name(path.name + ".partial")
    partial.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n")
    os.replace(partial, path)
