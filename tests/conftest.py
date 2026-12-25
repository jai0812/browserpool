"""Shared test configuration."""

import os
import socket
from typing import Any, NoReturn

import pytest
from hypothesis import settings

# `make test-deep` searches much further: some real bugs need thousands of random cases.
settings.register_profile("quick", max_examples=400, deadline=None)
settings.register_profile("deep", max_examples=8000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "quick"))


class NetworkBlockedError(RuntimeError):
    """Raised when a test tries to use the network."""


def _blocked(*_args: Any, **_kwargs: Any) -> NoReturn:
    raise NetworkBlockedError("tests must run without network access")


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail any Python-level connection or name lookup made during a test."""
    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", _blocked)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked)
