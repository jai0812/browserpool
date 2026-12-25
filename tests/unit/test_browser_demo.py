"""T109-T114: the browser demo, with a pretend browser. No real browser starts here."""

import re
from pathlib import Path

import pytest

from browserpool.adapters import measure as m
from browserpool.adapters.fixture import PAGE


class FakeBrowser:
    def __init__(self, owner: "FakeFactory", folder: Path) -> None:
        self.owner, self.folder, self.visits = owner, folder, 0

    def visit(self, url: str) -> None:
        self.visits += 1
        if self.owner.broken:
            raise RuntimeError("page failed")

    def close(self) -> None:
        self.owner.open -= 1


class FakeFactory:
    def __init__(self, broken: bool = False) -> None:
        self.broken = broken
        self.open = self.most_open = 0
        self.made: list[FakeBrowser] = []

    def create(self, folder: Path) -> FakeBrowser:
        assert not any(folder.iterdir()), "the profile must be empty"
        self.open += 1
        self.most_open = max(self.most_open, self.open)
        self.made.append(FakeBrowser(self, folder))
        return self.made[-1]


def test_every_session_gets_its_own_browser_and_profile(tmp_path: Path) -> None:
    factory = FakeFactory()
    sessions = m.measure(factory, "x", 5, discard=2, idle_s=0, workspace=tmp_path)
    assert len(sessions) == 10
    assert len(factory.made) == 12
    assert {b.visits for b in factory.made} == {1}
    assert len({b.folder for b in factory.made}) == 12
    assert factory.most_open == 1
    assert factory.open == 0
    assert not list(tmp_path.iterdir())


def test_browser_and_profile_are_removed_when_a_page_fails(tmp_path: Path) -> None:
    factory = FakeFactory(broken=True)
    with pytest.raises(RuntimeError, match="page failed"):
        m.serve_one(factory, "x", "cold", 0, tmp_path)
    assert factory.open == 0
    assert not list(tmp_path.iterdir())


def test_only_a_cold_request_waits_for_the_start(tmp_path: Path) -> None:
    cold = m.serve_one(FakeFactory(), "x", "cold", 0, tmp_path)
    warm = m.serve_one(FakeFactory(), "x", "prewarmed", 0, tmp_path)
    assert cold.wait_s == cold.start_s + cold.page_s
    assert warm.wait_s == warm.page_s


def test_conditions_are_interleaved_in_pairs(tmp_path: Path) -> None:
    sessions = m.measure(FakeFactory(), "x", 20, discard=0, idle_s=0, workspace=tmp_path)
    pairs = [(a.condition, b.condition) for a, b in zip(sessions[::2], sessions[1::2], strict=True)]
    assert {frozenset(p) for p in pairs} == {frozenset({"cold", "prewarmed"})}
    assert len(set(pairs)) == 2, "both orders should occur"


def test_summary_counts_the_target_inclusively() -> None:
    rows = [m.Session("cold", 0, 0, w, 0) for w in (0.5, 1.0, 1.5)]
    rows += [m.Session("prewarmed", 0, 0, 0.1, 0)]
    summary = m.summarize(rows)
    assert summary["cold"]["within_1s"] == 2
    assert summary["cold"]["sessions"] == 3


def test_page_uses_nothing_from_outside() -> None:
    assert not re.search(rb"https?://|src=", PAGE)
