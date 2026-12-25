"""The dashboard asks only for metrics that exist, and nothing listens publicly."""

import json
import re
from pathlib import Path

from browserpool.api.metrics import Metrics

ROOT = Path(__file__).parents[2]
DASHBOARD = ROOT / "monitoring" / "grafana" / "dashboards" / "browserpool.json"


def test_dashboard_uses_only_exported_metrics() -> None:
    families = {f.name: f.type for f in Metrics().registry.collect()}
    known = set(families) | {f"{n}_total" for n, kind in families.items() if kind == "counter"}
    known |= {f"{n}_bucket" for n, kind in families.items() if kind == "histogram"}
    panels = json.loads(DASHBOARD.read_text())["panels"]
    used = {
        name
        for panel in panels
        for target in panel["targets"]
        for name in re.findall(r"browserpool_\w+", target["expr"])
    }
    assert used
    assert used <= known


def test_everything_listens_on_this_computer_only() -> None:
    script = (ROOT / "scripts" / "monitor.sh").read_text()
    assert "--web.listen-address=127.0.0.1:" in script
    assert "GF_SERVER_HTTP_ADDR=127.0.0.1" in script
    assert "0.0.0.0" not in script  # noqa: S104 - checking that it is absent
    assert 'host="127.0.0.1"' in (ROOT / "src" / "browserpool" / "cli.py").read_text()
    assert "PASSWORD" not in script
