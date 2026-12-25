"""Draw the site's flowcharts as inline SVG that follows the page's colors."""

from html import escape

ARROW = (
    '<defs><marker id="{id}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" '
    'markerHeight="8" orient="auto-start-reverse"><path d="M0 0 8 4 0 8z" class="tip"/>'
    "</marker></defs>"
)


class Chart:
    def __init__(self, name: str, width: int, height: int, title: str) -> None:
        self.name, self.width, self.height, self.title = name, width, height, title
        self.parts: list[str] = [ARROW.format(id=f"tip-{name}")]

    def text(self, x: float, y: float, words: str, kind: str = "", anchor: str = "middle") -> None:
        self.parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="{kind}">{escape(words)}</text>'
        )

    def box(self, x: int, y: int, w: int, h: int, name: str, *notes: str, kind: str = "") -> None:
        self.parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="box {kind}"/>'
        )
        top = y + h / 2 + 6 - len(notes) * 10
        self.text(x + w / 2, top, name, f"name {kind}")
        for i, note in enumerate(notes):
            self.text(x + w / 2, top + 21 + i * 19, note, f"note {kind}")

    def zone(self, x: int, y: int, w: int, h: int, name: str) -> None:
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" class="zone"/>')
        self.text(x + 16, y + 26, name, "zonename", "start")

    def arrow(
        self,
        *points: tuple[int, int],
        label: str = "",
        at: tuple[int, int] = (0, 0),
        anchor: str = "middle",
        kind: str = "",
    ) -> None:
        path = " ".join(f"{'L' if i else 'M'}{x} {y}" for i, (x, y) in enumerate(points))
        self.parts.append(
            f'<path d="{path}" class="arrow {kind}" marker-end="url(#tip-{self.name})"/>'
        )
        if label:
            self.text(*at, label, "note", anchor)

    def svg(self) -> str:
        return (
            f'<div class="chart" tabindex="0" role="group" aria-label="{escape(self.title)}">'
            f'<svg viewBox="0 0 {self.width} {self.height}" '
            f'style="min-width:{self.width * 0.72:.0f}px" '
            f'role="img" aria-label="{escape(self.title)}">{"".join(self.parts)}</svg></div>'
        )


def system() -> str:
    c = Chart(
        "system",
        1120,
        520,
        "System design. Scenarios generate demand. The engine runs the pool and shows the "
        "autoscaler only what an operator could see. The autoscaler replies with starts and "
        "retirements. A ledger records cost and service, which feed the comparison and dashboard.",
    )
    c.zone(20, 20, 250, 480, "Demand")
    c.zone(300, 20, 480, 480, "Every 15 seconds")
    c.zone(810, 20, 290, 480, "Evidence")
    c.box(45, 70, 200, 78, "Scenario", "demand, limits, prices")
    c.box(45, 200, 200, 78, "Trace generator", "one seed, one crowd")
    c.box(45, 330, 200, 92, "Fixed requests", "identical for", "every autoscaler")
    c.arrow((145, 148), (145, 198))
    c.arrow((145, 278), (145, 328))
    c.box(330, 70, 200, 92, "Forecaster", "LightGBM or simpler,", "retrained each day")
    c.box(560, 70, 190, 92, "Guard", "falls back if the", "forecast is poor")
    c.box(560, 210, 190, 78, "Autoscaler", "how many spares?", kind="pred")
    c.box(
        330,
        340,
        420,
        100,
        "Pool engine",
        "starts, queues, failures, capacity limits",
        "one session per browser, then destroyed",
        kind="deep",
    )
    c.arrow((530, 116), (558, 116))
    c.arrow((655, 162), (655, 208))
    c.arrow((700, 288), (700, 338), label="start, retire", at=(710, 318), anchor="start")
    c.arrow((430, 340), (430, 164), label="past arrivals only", at=(420, 262), anchor="end")
    c.arrow((500, 340), (500, 249), (558, 249), label="pool state", at=(510, 318), anchor="start")
    c.arrow((245, 384), (328, 384))
    c.box(840, 70, 230, 78, "Dashboard", "Prometheus and Grafana")
    c.box(840, 200, 230, 78, "Comparison", "cost at equal service")
    c.box(840, 344, 230, 92, "Exact ledger", "time in every state,", "every wait, every dollar")
    c.arrow((750, 390), (838, 390))
    c.arrow((955, 344), (955, 280))
    c.arrow((750, 360), (796, 360), (796, 109), (838, 109))
    return c.svg()


def lifecycle() -> str:
    c = Chart(
        "life",
        560,
        400,
        "One browser's life: starting, ready, busy, cleaning up, gone. A busy browser never "
        "becomes ready again.",
    )
    c.box(4, 76, 136, 78, "Starting", "2 s typical")
    c.box(212, 76, 136, 78, "Ready", "costs money", kind="pred")
    c.box(420, 76, 136, 78, "Busy", "one customer", kind="deep")
    c.box(420, 300, 136, 78, "Cleaning up", "nothing is kept")
    c.box(212, 300, 136, 78, "Gone")
    c.arrow((140, 115), (210, 115))
    c.arrow((348, 115), (418, 115))
    c.arrow((510, 154), (510, 298), label="session", at=(502, 196), anchor="end")
    c.text(502, 214, "ends", "note", "end")
    c.arrow((420, 339), (350, 339))
    c.arrow(
        (280, 154),
        (280, 244),
        (450, 244),
        (450, 298),
        label="no longer needed",
        at=(290, 236),
        anchor="start",
    )
    c.arrow((72, 154), (72, 339), (210, 339), label="start failed", at=(82, 330), anchor="start")
    c.arrow(
        (488, 76), (488, 40), (280, 40), (280, 74), label="never reused", at=(384, 22), kind="no"
    )
    c.parts.append('<path d="M375 31l18 18m0-18l-18 18" class="cross"/>')
    return c.svg()


def guard() -> str:
    c = Chart(
        "guard",
        560,
        460,
        "What happens when a forecast cannot be trusted. Missing, outdated or invalid forecasts "
        "hand over to a cautious conventional autoscaler. A forecast that has lately been worse "
        "than a moving average hands over to one with the same reserve.",
    )
    questions = (
        "Is there a forecast?",
        "Has it beaten a simple average lately?",
        "Are the counts under 2 minutes old?",
        "Is the number valid?",
    )
    for i, question in enumerate(questions):
        y = 8 + i * 88
        c.box(4, y, 334, 54, question)
        c.arrow((171, y + 54), (171, y + 86), label="yes", at=(183, y + 76), anchor="start")
        c.arrow((338, y + 27), (394, y + 27), label="no", at=(364, y + 18))
        c.box(396, y, 160, 54, "Same reserve" if i == 1 else "Extra reserve", kind="conv")
    c.box(4, 360, 334, 78, "Use the forecast", "BrowserPool sizes the pool", kind="pred")
    c.text(476, 392, "An ordinary autoscaler", "note")
    c.text(476, 412, "steps in", "note")
    return c.svg()


def method() -> str:
    c = Chart(
        "method",
        1120,
        190,
        "How a claim was earned, in order: tune, validate, freeze the plan, open the locked "
        "data once, recalculate with separate code, then change the assumptions.",
    )
    steps = (
        ("Tune", "3 seeds, 24 settings", "per autoscaler", ""),
        ("Validate", "4 new seeds", "", ""),
        ("Freeze", "plan, settings and", "pass rules in writing", ""),
        ("Open once", "10 locked seeds,", "later days", "pred"),
        ("Recalculate", "with separate code", "", ""),
        ("Stress", "change 11", "assumptions", ""),
    )
    for i, (name, a, b, kind) in enumerate(steps):
        x = 12 + i * 186
        c.box(x, 44, 158, 100, name, *(n for n in (a, b) if n), kind=kind)
        if i:
            c.arrow((x - 28, 94), (x - 2, 94))
    c.text(477, 26, "nothing may change after this point", "note")
    c.arrow((463, 178), (1100, 178), kind="rule")
    return c.svg()


def service() -> str:
    c = Chart(
        "service",
        1000,
        250,
        "The local service: a client calls the API, one worker replays a simulation from a queue "
        "of four, and Prometheus and Grafana show live metrics.",
    )
    for x, name, note in (
        (12, "Client", "this computer only"),
        (212, "API", "approved options"),
        (412, "Queue", "four at most"),
        (612, "Replay", "one at a time"),
    ):
        c.box(x, 24, 160, 74, name, note)
        if x > 12:
            c.arrow((x - 40, 61), (x - 2, 61))
    c.box(812, 24, 176, 74, "Saved results")
    c.arrow((772, 61), (810, 61))
    c.box(412, 160, 160, 74, "Grafana", "dashboard")
    c.box(612, 160, 160, 74, "Prometheus", "live metrics")
    c.arrow((692, 98), (692, 158), label="read only", at=(702, 134), anchor="start")
    c.arrow((612, 197), (574, 197))
    return c.svg()


DIAGRAMS = {
    "system": system,
    "lifecycle": lifecycle,
    "guard": guard,
    "method": method,
    "service": service,
}
