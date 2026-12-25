"""Checks on the package and the test environment itself."""

import socket
import tomllib
from pathlib import Path

import pytest

import browserpool

ROOT = Path(__file__).parents[2]


def test_version_matches_project_metadata() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert browserpool.__version__ == project["version"]


def test_connections_are_blocked() -> None:
    with socket.socket() as sock, pytest.raises(RuntimeError, match="without network"):
        sock.connect(("127.0.0.1", 9))


def test_name_lookups_are_blocked() -> None:
    with pytest.raises(RuntimeError, match="without network"):
        socket.getaddrinfo("example.com", 443)
