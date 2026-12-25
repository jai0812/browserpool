"""The website builds from the documents, and the public copy leaves private files out."""

import re
from pathlib import Path

import pytest

from scripts.reports.tables import ROOT
from scripts.website import build
from scripts.website.export import PRIVATE, export, files


def test_site_has_no_gaps_or_broken_links(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    site = tmp_path / "public"
    monkeypatch.setattr(build, "OUTPUT", site)
    build.main()
    pages = {p.resolve(): p.read_text() for p in site.rglob("*.html")}
    ids = {p: set(re.findall(r'id="([^"]+)"', text)) for p, text in pages.items()}
    assert len(pages) > 20
    for file, text in pages.items():
        assert "{{" not in text
        for link in re.findall(r'(?:href|src)="([^"]+)"', text):
            if re.match(r"[a-z]+:", link):
                continue
            path, _, anchor = link.partition("#")
            path = path.split("?")[0]
            base = site / path[1:] if path.startswith("/") else file.parent / path
            target = base.resolve() if path else file
            target = target / "index.html" if target.is_dir() else target
            assert target.exists(), (file.name, link)
            assert not anchor or anchor in ids[target], (file.name, link)


def test_public_copy_leaves_out_private_files(tmp_path: Path) -> None:
    if not (ROOT / ".git").exists():
        pytest.skip("needs a Git checkout")
    count = export(tmp_path / "copy")
    names = [str(p.relative_to(tmp_path / "copy")) for p in (tmp_path / "copy").rglob("*")]
    assert count == len(files()) > 100
    assert not [n for n in names if n.startswith(PRIVATE)]
    assert "PROJECT_SPEC" not in (tmp_path / "copy" / "README.md").read_text()
