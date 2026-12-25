"""Draw every figure in the reports from published results. Run with --only NAME for one."""

# Drawing coordinates and XML are easier to check on one line.
# ruff: noqa: E501

import argparse
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from scripts.reports.svg import (
    AQUA,
    BLUE,
    GREY,
    GRID,
    ORANGE,
    PALE,
    PALE_AQUA,
    PALE_BLUE,
    PALE_ORANGE,
    SOFT,
    Canvas,
)
from scripts.reports.tables import NAMES, RESULTS, ROOT, percents, tables

FIGURES = ROOT / "docs" / "reports" / "figures"
DATA = ROOT / "docs" / "reports" / "data"
FINAL = RESULTS / "final-test.md"
MAIN = ("w04-random-pulses", "w14-combined", "w03-scheduled-batches")


def final_rows() -> dict[str, dict[str, str]]:
    rows = tables(FINAL, "Primary")[0] + tables(FINAL, "Other")[0] + tables(FINAL, "Unseen")[0]
    return {row["Scenario"]: row for row in rows}


def final_costs() -> dict[tuple[str, str], tuple[float, float, str]]:
    """Total cost, cost above cold start and service for every policy in the final test."""
    return {
        (r["Scenario"], r["Policy"]): (
            float(r["Cost (USD)"]),
            float(r["Cost above cold start"]),
            r["Within 1 s"],
        )
        for r in tables(FINAL, "Every policy")[0]
    }


def problem() -> Canvas:
    c = Canvas(
        1000, 400, "The balancing act", "Illustration. Squares are browsers, circles are people."
    )
    panels = (
        ("Too few ready", "People wait", 2, 6, ORANGE),
        ("About right", "Fast, with little waste", 7, 6, AQUA),
        ("Too many ready", "Fast, but money is wasted", 18, 6, ORANGE),
    )
    for i, (name, result, ready, people, color) in enumerate(panels):
        x = 24 + i * 324
        c.rect(x, 84, 304, 290, PALE, 12)
        c.text(x + 20, 116, name, size=19, bold=True)
        c.text(x + 20, 352, result, size=16, color=SOFT)
        c.rect(x + 20, 366, 264, 4, color, 2)
        c.text(x + 20, 146, "Ready browsers", size=14, color=SOFT)
        for n in range(ready):
            used = n < people
            left, top = x + 20 + (n % 9) * 30, 158 + (n // 9) * 32
            c.rect(left, top, 24, 24, BLUE if used else "#ffffff", 5, BLUE if used else GREY)
        c.text(x + 20, 256, "People arriving now", size=14, color=SOFT)
        for n in range(people):
            c.dot(x + 32 + n * 30, 284, BLUE if n < ready else ORANGE, 12)
    return c


def system() -> Canvas:
    c = Canvas(
        1000,
        430,
        "How BrowserPool works",
        "Every scaling policy faces exactly the same simulated requests.",
    )
    c.box(24, 180, 150, 90, "Scenario", ["pattern of demand", "+ random seed"], PALE, GREY)
    c.box(224, 180, 150, 90, "Demand trace", ["every request,", "fixed in advance"], PALE, GREY)
    c.box(430, 92, 210, 80, "Forecast models", ["learn from past days only"], PALE_ORANGE, ORANGE)
    c.box(
        700, 92, 260, 80, "Scaling policy", ["chooses how many to keep ready"], PALE_ORANGE, ORANGE
    )
    c.box(430, 245, 210, 100, "Simulator", ["start-up, queues, limits,", "failures, exact timing"])
    c.box(700, 325, 260, 80, "Results", ["service, cost, run record"], PALE_AQUA, AQUA)
    c.arrow([(174, 225), (222, 225)])
    c.arrow([(300, 180), (300, 132), (428, 132)])
    c.arrow([(300, 270), (300, 310), (428, 310)])
    c.arrow([(640, 132), (698, 132)])
    c.arrow([(640, 262), (740, 262), (740, 174)])
    c.text(728, 214, "what an operator could see", size=14, color=SOFT, anchor="end")
    c.arrow([(880, 172), (880, 290), (642, 290)])
    c.text(892, 236, "launch / retire", size=14, color=SOFT)
    c.arrow([(640, 335), (698, 335)])
    return c


def lifecycle() -> Canvas:
    c = Canvas(
        1000,
        330,
        "The life of one browser",
        "Each browser serves one person, then is destroyed. It never returns to the ready pool.",
    )
    c.box(24, 120, 170, 80, "Starting", ["usually 2 s,", "sometimes 8 s or more"], PALE, GREY)
    c.box(264, 120, 150, 80, "Ready", ["waiting for a person"], PALE_AQUA, AQUA)
    c.box(484, 120, 150, 80, "Busy", ["serving one session"])
    c.box(704, 120, 130, 80, "Cleaning up", [], PALE, GREY)
    c.box(884, 120, 92, 80, "Gone", [], PALE, GREY)
    for a, b in ((194, 262), (414, 482), (634, 702), (834, 882)):
        c.arrow([(a, 160), (b, 160)])
    c.arrow([(340, 200), (340, 255), (770, 255), (770, 202)], "not needed", (555, 277))
    c.arrow([(110, 200), (110, 300), (930, 300), (930, 202)], "start-up failed", (520, 320))
    return c


def lead_time() -> Canvas:
    c = Canvas(
        1000,
        300,
        "Why the pool must look ahead",
        "A browser requested now may only be ready about 23 seconds later.",
    )
    y = 180
    c.line([(60, y), (950, y)], SOFT, 2)
    scale = 28.0
    for start, length, name, color in (
        (0, 15, "15 s until the next decision", BLUE),
        (15, 8, "8 s slow start-up", ORANGE),
    ):
        c.rect(60 + start * scale + 1, y - 34, length * scale - 2, 28, color, 4)
        c.text(60 + (start + length / 2) * scale, y - 46, name, anchor="middle")
    for s in (0, 5, 10, 15, 20, 25, 30):
        c.line([(60 + s * scale, y), (60 + s * scale, y + 7)], SOFT, 1.5)
        c.text(60 + s * scale, y + 27, f"{s} s", size=14, color=SOFT, anchor="middle")
    c.text(
        60,
        y + 66,
        "The policy must already hold enough browsers for everyone who arrives in this window.",
    )
    c.text(
        60,
        y + 90,
        "Conventional policies use recent demand to guess that number. Predictive policies forecast it.",
        color=SOFT,
    )
    return c


def demand() -> Canvas:
    data = json.loads((DATA / "demand.json").read_text())
    c = Canvas(
        1000,
        560,
        "Six of the demand patterns",
        "Simulated requests per 5 minutes over one weekday, seed 11. Each panel has its own scale.",
    )
    for i, (scenario, counts) in enumerate(data["counts"].items()):
        x, y = 60 + (i % 3) * 318, 120 + (i // 3) * 225
        w, h = 262, 140
        top = max(counts)
        c.text(x, y - 14, NAMES[scenario], size=16, bold=True)
        for share in (0, 1):
            c.line([(x, y + h * (1 - share)), (x + w, y + h * (1 - share))])
        c.text(x - 8, y + 5, str(top), size=13, color=SOFT, anchor="end")
        c.text(x - 8, y + h + 4, "0", size=13, color=SOFT, anchor="end")
        points = [
            (x + w * n / (len(counts) - 1), y + h * (1 - v / top)) for n, v in enumerate(counts)
        ]
        c.area(points, y + h, BLUE)
        c.line(points, BLUE, 2)
        for hour in (0, 6, 12, 18, 24):
            c.text(
                x + w * hour / 24, y + h + 22, f"{hour}:00", size=13, color=SOFT, anchor="middle"
            )
    return c


def surge() -> Canvas:
    data: dict[str, list[float]] = json.loads((DATA / "surge.json").read_text())
    note = f"Simulated example: random surges, seed {data['seed']}. One point every 15 seconds."
    c = Canvas(1000, 600, "One surge, two policies", note)
    minutes = data["minutes"]
    x0, x1 = 80.0, 960.0
    span = minutes[-1] - minutes[0]

    def across(minute: float) -> float:
        return x0 + (x1 - x0) * (minute - minutes[0]) / span

    for y, h, name, series in (
        (130, 130, "People arriving per 15 seconds", (("arrivals", GREY),)),
        (340, 190, "Browsers ready and waiting", (("conventional", BLUE), ("predictive", ORANGE))),
    ):
        top = max(max(data[key]) for key, _ in series)
        step = next(s for s in (5, 10, 20, 25, 50, 100) if top / s <= 5)
        limit = (int(top / step) + 1) * step
        c.text(x0, y - 18, name, size=16, bold=True)
        for tick in range(0, limit + 1, step):
            level = y + h * (1 - tick / limit)
            c.line([(x0, level), (x1, level)])
            c.text(x0 - 10, level + 5, str(tick), size=13, color=SOFT, anchor="end")
        for key, color in series:
            points = [
                (across(m), y + h * (1 - v / limit))
                for m, v in zip(minutes, data[key], strict=True)
            ]
            if key == "arrivals":
                c.area(points, y + h, SOFT)
                c.line(points, SOFT, 2)
            else:
                c.line(points, color, 2.5)
    c.legend(560, 322, (("Conventional", BLUE), ("Predictive", ORANGE)))
    for minute in range(0, int(span) + 1, 5):
        c.text(across(minutes[0] + minute), 554, str(minute), size=13, color=SOFT, anchor="middle")
    c.text((x0 + x1) / 2, 582, "Minutes", size=14, color=SOFT, anchor="middle")
    return c


def surge_costs() -> Canvas:
    costs = final_costs()
    names = (
        ("Predictive", "predictive_point"),
        ("Recent-demand tracking", "target_tracking"),
        ("Reactive", "reactive"),
        ("Fixed number of spares", "fixed"),
        ("Timetable", "scheduled"),
    )
    c = Canvas(
        1000,
        380,
        "On random surges, forecasting cost the least",
        "Final test, simulated. Cost above keeping no spares, in dollars over ten 11-day runs.",
    )
    top = max(costs["w04-random-pulses", kind][1] for _, kind in names)
    for i, (name, kind) in enumerate(names):
        y = 100 + i * 52
        value, service = costs["w04-random-pulses", kind][1:]
        width = 480 * value / top
        c.text(230, y + 17, name, anchor="end")
        c.rect(242, y, width, 24, ORANGE if kind == "predictive_point" else BLUE, 4)
        c.text(252 + width, y + 17, f"${value:,.0f}", bold=True)
        c.text(970, y + 17, f"{service} within 1 s", size=14, color=SOFT, anchor="end")
    c.line([(242, 90), (242, 350)], GREY, 1.5)
    return c


def final_changes() -> Canvas:
    rows = final_rows()
    order = [s for s in (*MAIN, "w15-unseen", *sorted(rows)) if s != "w12-capacity-cap"]
    order = list(dict.fromkeys(order))
    c = Canvas(
        1000,
        690,
        "Savings are large on a few patterns and near zero on most",
        "Final test, simulated. Change in avoidable cost: predictive against conventional policy.",
    )
    y0, step = 150, 34
    bottom = y0 + step * len(order) - 10
    low, high = -45, 10
    for x, name, column in (
        (215, "As tuned", "Change as tuned"),
        (615, "At equal service", "Change at equal service"),
    ):
        width = 340.0

        def across(value: float, left: float = x, w: float = width) -> float:
            return left + w * (value - low) / (high - low)

        c.text(x, 100, name, size=17, bold=True)
        for tick in (-40, -30, -20, -10, 0, 10):
            c.line(
                [(across(tick), y0 - 22), (across(tick), bottom)],
                SOFT if tick == 0 else GRID,
                1.5 if tick == 0 else 1,
            )
            c.text(
                across(tick),
                bottom + 22,
                f"{tick:+d}%" if tick else "0%",
                size=13,
                color=SOFT,
                anchor="middle",
            )
        c.line([(across(-15), y0 - 22), (across(-15), bottom)], SOFT, 1.5, "6 4")
        c.text(across(-15), y0 - 28, "15% goal", size=13, color=SOFT, anchor="middle")
        for i, scenario in enumerate(order):
            y = y0 + i * step
            value, down, up = percents(rows[scenario][column])[:3]
            color = ORANGE if up < -2 else GREY if down >= -2 and up <= 2 else BLUE
            c.line([(across(down), y), (across(up), y)], color, 3)
            c.dot(across(value), y, color, 7)
    for i, scenario in enumerate(order):
        c.text(200, y0 + i * step + 5, NAMES[scenario], anchor="end", bold=scenario in MAIN)
    c.legend(
        215, bottom + 56, (("Cheaper by over 2%", ORANGE), ("Within 2%", GREY), ("Other", BLUE))
    )
    c.text(24, bottom + 56, "Bold: main claims", size=14, color=SOFT)
    return c


def final_bill() -> Canvas:
    rows, costs = final_rows(), final_costs()
    c = Canvas(
        1000,
        520,
        "Most of the bill cannot be avoided",
        "Final test, simulated. Total cost as a share of the conventional policy's bill.",
    )
    c.legend(
        230,
        98,
        (
            ("Unavoidable: the sessions themselves", GREY),
            ("Avoidable, conventional", BLUE),
            ("Avoidable, predictive", ORANGE),
        ),
    )
    for i, scenario in enumerate((*MAIN, "w15-unseen")):
        y = 128 + i * 94
        row = rows[scenario]
        whole = costs[scenario, row["Conventional"]][0]
        cold = costs[scenario, "cold"][0]
        c.text(215, y + 36, NAMES[scenario], size=16, bold=True, anchor="end")
        for n, (policy, color) in enumerate(
            ((row["Conventional"], BLUE), (row["Predictive"], ORANGE))
        ):
            top = y + n * 30
            total = costs[scenario, policy][0]
            base, extra = 640 * cold / whole, 640 * (total - cold) / whole
            c.rect(230, top, base - 1, 24, GREY)
            c.rect(230 + base + 1, top, extra - 1, 24, color, 4)
            c.text(238 + base + extra, top + 17, f"{total / whole:.1%}", bold=True)
    c.line([(230, 116), (230, 490)], SOFT, 1.5)
    return c


def forecast_gain() -> Canvas:
    rows = tables(RESULTS / "forecasts-development.md", "Improvement over `ewma`")[0]
    parsed = []
    for row in rows:
        scenario, _, series = row["Demand"].partition(" (")
        name = NAMES[scenario] + (" (heavy)" if series.startswith("heavy") else "")
        parsed.append((name, percents(row["tree_poisson"])[0], percents(row["true_rate"])[0]))
    parsed.sort(key=lambda r: -r[1])
    c = Canvas(
        1000,
        660,
        "Machine learning predicts better only where demand has structure",
        "Development data, simulated. Error removed compared with a moving average, 30 seconds ahead.",
    )
    c.legend(240, 98, (("LightGBM", ORANGE), ("Best possible: knows the true rate", GREY)))

    def across(value: float) -> float:
        return 240 + 720 * (value + 22) / 80

    bottom = 140 + 32 * len(parsed)
    for tick in (-20, 0, 20, 40):
        c.line(
            [(across(tick), 118), (across(tick), bottom)],
            SOFT if tick == 0 else GRID,
            1.5 if tick == 0 else 1,
        )
        c.text(
            across(tick),
            bottom + 22,
            f"{tick:+d}%" if tick else "0%",
            size=13,
            color=SOFT,
            anchor="middle",
        )
    for i, (name, model, best) in enumerate(parsed):
        y = 138 + i * 32
        c.text(225, y + 5, name, anchor="end")
        c.line([(across(model), y), (across(best), y)], GRID, 4)
        c.dot(across(best), y, GREY, 7)
        c.dot(across(model), y, ORANGE, 7)
    return c


def held_up() -> Canvas:
    rows = final_rows()
    # Validation figures are the seed-pooled changes published in predictive-validation.md.
    before = {
        r["Scenario"]: percents(r["Change above cold start"])[0]
        for r in tables(RESULTS / "predictive-validation.md", "Best conventional")[0]
    }
    c = Canvas(
        1000,
        340,
        "The savings held on data nothing had seen",
        "Simulated. Avoidable cost saved, with settings frozen before the final test.",
    )
    c.legend(230, 98, (("Validation, 4 seeds", GREY), ("Final test, 10 new seeds", ORANGE)))
    for i, scenario in enumerate(MAIN):
        y = 122 + i * 68
        c.text(215, y + 30, NAMES[scenario], size=16, bold=True, anchor="end")
        after = percents(rows[scenario]["Change as tuned"])[0]
        for n, (value, color) in enumerate(((before[scenario], GREY), (after, ORANGE))):
            width = 640 * -value / 40
            c.rect(230, y + n * 25, width, 22, color, 4)
            c.text(240 + width, y + n * 25 + 17, f"{-value:.1f}%", bold=True)
    c.line([(230, 114), (230, 322)], SOFT, 1.5)
    return c


def guard() -> Canvas:
    c = Canvas(
        1000,
        270,
        "The safety guard rescues a bad forecast",
        "Stress test, simulated. Requests ready within 1 second when the model cannot follow a jump in demand.",
    )
    for i, (name, value, color) in enumerate(
        (("Without the guard", 86.4, GREY), ("With the guard", 99.6, ORANGE))
    ):
        y = 105 + i * 56
        c.text(215, y + 18, name, anchor="end")
        c.rect(230, y, 6.6 * value, 26, color, 4)
        c.text(242 + 6.6 * value, y + 19, f"{value}%", bold=True)
    c.line([(230, 95), (230, 205)], SOFT, 1.5)
    c.line([(230 + 653.4, 95), (230 + 653.4, 205)], SOFT, 1.5, "6 4")
    c.text(230 + 653.4, 228, "Target: 99%", size=14, color=SOFT, anchor="middle")
    return c


def fallback() -> Canvas:
    c = Canvas(
        1000,
        520,
        "What happens when a forecast cannot be trusted",
        "Checked at every decision, every 15 seconds.",
    )
    checks = (
        "Is there a forecast?",
        "As good as a moving average lately?",
        "Are the counts recent?",
        "Is the forecast valid?",
    )
    for i, words in enumerate(checks):
        y = 92 + i * 82
        c.box(60, y, 330, 52, words)
        c.arrow([(225, y + 52), (225, y + 80)], "yes", (248, y + 72))
    c.box(60, 420, 330, 60, "Use the forecast", [], PALE_ORANGE, ORANGE)
    for y, reserve in (
        (92, "extra safety reserve"),
        (174, "same safety reserve"),
        (297, "extra safety reserve"),
    ):
        c.box(600, y - 4, 350, 60, "Conventional policy", [reserve], PALE, GREY)
    c.arrow([(390, 118), (598, 118)])
    c.arrow([(390, 200), (598, 200)])
    c.line([(390, 364), (500, 364), (500, 323)], SOFT, 2)
    c.line([(390, 282), (500, 282), (500, 323)], SOFT, 2)
    c.arrow([(500, 323), (598, 323)])
    for y in (118, 200, 282, 364):
        c.text(420, y - 8, "no", size=14, color=SOFT, anchor="middle")
    return c


def splits() -> Canvas:
    c = Canvas(
        1000,
        250,
        "Each day of data has one job",
        "56 simulated days per random seed. The final days stayed locked until the plan was approved.",
    )
    parts = (
        (0, 28, "Train", PALE_BLUE, BLUE),
        (28, 38, "Tune", PALE_BLUE, BLUE),
        (38, 45, "Check", PALE_BLUE, BLUE),
        (45, 56, "Final test", PALE_ORANGE, ORANGE),
    )
    for a, b, name, fill, edge in parts:
        x, w = 40 + a * 16.4, (b - a) * 16.4 - 3
        c.box(x, 105, w, 70, name, [f"days {a} to {b}"], fill, edge)
    c.text(
        40,
        214,
        "Separate random seeds were also used for tuning, checking and the final test.",
        color=SOFT,
    )
    return c


def method() -> Canvas:
    c = Canvas(
        1000,
        250,
        "How a claim was earned",
        "The order matters: nothing could be adjusted after the locked data was opened.",
    )
    steps = (
        ("Tune", "24 settings each"),
        ("Choose", "on tuning seeds"),
        ("Validate", "on 4 new seeds"),
        ("Freeze", "plan approved"),
        ("Open once", "10 new seeds"),
        ("Recheck", "separate code"),
    )
    for i, (name, words) in enumerate(steps):
        x = 24 + i * 162
        hot = name == "Open once"
        c.box(
            x,
            110,
            140,
            78,
            name,
            [words],
            PALE_ORANGE if hot else PALE_BLUE,
            ORANGE if hot else BLUE,
        )
        if i:
            c.arrow([(x - 22, 149), (x - 2, 149)])
    return c


def timeline() -> Canvas:
    c = Canvas(
        1000,
        400,
        "What was done each day",
        "Dates are from the development log. No work is recorded for 22 December.",
    )
    days = (
        (
            "21 December",
            [
                "Phase 0: foundations",
                "Phase 1: the simulator",
                "Phase 2: five policies",
                "Phase 3: seven models",
                "First upload to GitHub",
            ],
        ),
        (
            "23 December",
            [
                "Phase 4: act on forecasts",
                "Fallback and drift guard",
                "Validation on 4 new seeds",
                "Stress tests",
            ],
        ),
        (
            "24 December",
            [
                "Phase 5: plan and rehearsal",
                "Final test, opened once",
                "Separate recalculation",
                "Sensitivity check",
                "Three reports",
            ],
        ),
        (
            "25 December",
            [
                "Real browser starts",
                "Local API",
                "Live dashboard",
                "Results website",
            ],
        ),
    )
    c.line([(60, 116), (980, 116)], GREY, 3)
    for i, (day, work) in enumerate(days):
        x = 40 + i * 238
        c.dot(x + 20, 116, BLUE, 10)
        c.text(x + 40, 104, day, size=17, bold=True)
        c.rect(x, 142, 226, 226, PALE, 10)
        for n, words in enumerate(work):
            c.dot(x + 20, 173 + n * 38, BLUE, 5)
            c.text(x + 34, 178 + n * 38, words)
    return c


def tests() -> Canvas:
    counts = json.loads((DATA / "tests.json").read_text())
    c = Canvas(
        1000,
        380,
        "Automatic tests grew with every step",
        "Tests passed at the end of each step. None failed or were skipped at these points.",
    )
    top = max(counts.values())
    slot = 900 / len(counts)
    for i, (name, value) in enumerate(counts.items()):
        x, h = 50 + slot * i + slot / 2, 210 * value / top
        c.rect(x - 12, 320 - h, 24, h, BLUE, 4)
        c.text(x, 310 - h, str(value), size=16, bold=True, anchor="middle")
        c.text(x, 346, name, size=14, color=SOFT, anchor="middle")
    c.line([(50, 320), (950, 320)], SOFT, 1.5)
    return c


LABELS = {
    "usual": "Usual assumptions",
    "boot-1s": "Start-up 1 s",
    "boot-3s": "Start-up 3 s",
    "boot-10s": "Start-up 10 s",
    "sessions-half": "Sessions half as long",
    "sessions-double": "Sessions twice as long",
    "traffic-quarter": "A quarter of the traffic",
    "traffic-4x": "Four times the traffic",
    "free-launches": "No launch fee",
    "launches-5x": "Launch fee 5 times higher",
    "idle-half": "Idle browsers half price",
    "idle-double": "Idle browsers double price",
}


def sensitivity() -> Canvas:
    path = RESULTS / "sensitivity.md"
    c = Canvas(
        1000,
        640,
        "How the savings change with the assumptions",
        "Development data, simulated. Change in avoidable cost at equal service, retuned each time. Negative is cheaper.",
    )
    order = (*MAIN, "w02-seasonal")
    y0, step = 150, 36
    bottom = y0 + step * len(LABELS) - 14
    found = {s: {r["Condition"].rstrip("†‡"): r for r in tables(path, s)[0]} for s in order}
    values = {
        (s, k): percents(found[s][k]["Change at equal service"]) for s in order for k in LABELS
    }
    low = min(-10.0, *(v[1] for v in values.values() if len(v) > 2))
    high = max(10.0, *(v[2] for v in values.values() if len(v) > 2))
    low, high = 40 * (low // 40), 20 * -(-high // 20)
    for n, scenario in enumerate(order):
        x, width = 215 + n * 196, 172.0

        def across(value: float, left: float = x, w: float = width) -> float:
            return left + w * (value - low) / (high - low)

        c.text(x, 104, NAMES[scenario], size=16, bold=True)
        for tick in range(int(low), int(high) + 1, 40):
            c.line(
                [(across(tick), y0 - 24), (across(tick), bottom)],
                SOFT if tick == 0 else GRID,
                1.5 if tick == 0 else 1,
            )
            c.text(
                across(tick),
                bottom + 22,
                f"{tick:+d}%" if tick else "0%",
                size=12,
                color=SOFT,
                anchor="middle",
            )
        for i, key in enumerate(LABELS):
            got = values[scenario, key]
            if len(got) < 3:
                c.rect(across(0) - 14, y0 + i * step - 10, 28, 20, "#ffffff")
                c.text(across(0), y0 + i * step + 5, "n/a", size=13, color=SOFT, anchor="middle")
                continue
            color = ORANGE if got[2] < -2 else GREY if got[1] >= -2 and got[2] <= 2 else BLUE
            c.line([(across(got[1]), y0 + i * step), (across(got[2]), y0 + i * step)], color, 3)
            c.dot(across(got[0]), y0 + i * step, color, 6)
    for i, key in enumerate(LABELS):
        c.text(200, y0 + i * step + 5, LABELS[key], anchor="end", bold=key == "usual")
    c.legend(
        215, bottom + 54, (("Cheaper by over 2%", ORANGE), ("Within 2%", GREY), ("Other", BLUE))
    )
    return c


ALL: dict[str, Callable[[], Canvas]] = {
    f.__name__: f
    for f in (
        problem, system, lifecycle, lead_time, demand, surge, surge_costs, final_changes, final_bill,
        forecast_gain, held_up, guard, fallback, splits, method, timeline, tests, sensitivity,
    )
}  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="*", choices=ALL, default=list(ALL))
    FIGURES.mkdir(parents=True, exist_ok=True)
    chosen = parser.parse_args().only
    drawings = {name: ALL[name]() for name in chosen}
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda item: item[1].save(FIGURES / f"{item[0]}.png"), drawings.items()))
    print(f"{len(drawings)} figures in {FIGURES.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
