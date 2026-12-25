"""Build the public website. Result numbers are read from the published tables."""

import hashlib
import json
import re
import shutil
from html import escape

from markdown_it import MarkdownIt
from markdown_it.token import Token

from browserpool.config import US, load_scenario
from browserpool.controller.pool import PoolSettings
from scripts.reports.tables import NAMES, RESULTS, ROOT, percents, tables
from scripts.website.diagrams import DIAGRAMS

SITE = ROOT / "website"
OUTPUT = SITE / "public"
ADDRESS = "browserpool.sharmajai.com"
REPO = "https://github.com/jai0812/browserpool"
ZIP = f"{REPO}/archive/refs/heads/main.zip"
REPORT_FILES = ("1-simple-guide", "2-technical-report", "3-complete-documentation")
# Published documents: page name, title and source, by group.
LIBRARY = {
    "Reports": (
        ("simple-guide", "Simple guide", "reports/source/1-simple-guide.md"),
        ("technical-report", "Technical report", "reports/source/2-technical-report.md"),
        (
            "complete-documentation",
            "Complete documentation",
            "reports/source/3-complete-documentation.md",
        ),
    ),
    "Design": (
        ("architecture", "Architecture", "ARCHITECTURE.md"),
        ("decisions", "Design decisions", "DECISIONS.md"),
        ("production-readiness", "Production readiness", "PRODUCTION_READINESS.md"),
        ("data-card", "Data card", "DATA_CARD.md"),
        ("model-card", "Model card", "MODEL_CARD.md"),
    ),
    "Evidence": (
        ("experiments", "Experiments", "EXPERIMENTS.md"),
        ("final-test-plan", "Final test plan", "FINAL_TEST_PLAN.md"),
        ("test-plan", "Test plan", "TEST_PLAN.md"),
        ("progress", "Progress report", "PROGRESS.md"),
        ("development-log", "Development log", "DEVELOPMENT_LOG.md"),
    ),
    "Result tables": (
        ("results-final-test", "Final test", "results/final-test.md"),
        ("results-sensitivity", "Changed assumptions", "results/sensitivity.md"),
        ("results-forecasts", "Forecast models", "results/forecasts-development.md"),
        ("results-baselines", "Ordinary autoscalers", "results/baselines-development.md"),
        ("results-validation", "Validation", "results/predictive-validation.md"),
        ("results-stress", "Stress tests", "results/predictive-stress.md"),
        ("results-development", "Development runs", "results/predictive-development.md"),
        ("results-rehearsal", "Final test rehearsal", "results/final-test-rehearsal.md"),
        ("results-browser-starts", "Real browser starts", "results/browser-starts.md"),
    ),
}
MERMAID = {
    "Trace generator": "system",
    "stateDiagram": "lifecycle",
    "Forecast present": "guard",
    "Queue of 4": "service",
}
ICON = (
    '<svg viewBox="0 0 16 16" aria-hidden="true"><path fill="#a9d5d8" d="M0 0h7v7H0zM9 0h7v7H9zM0 9'
    'h7v7H0z"/><path fill="#ff8146" d="M9 9h7v7H9z"/></svg>'
)
STORIES = {
    "w01-stationary": "The same average demand all week.",
    "w02-seasonal": "Busy afternoons, quiet nights and slower weekends.",
    "w03-scheduled-batches": "Daily cycles, plus jobs that start at set times.",
    "w04-random-pulses": "Short surges at times nobody announced.",
    "w05-step-change": "Demand jumps one day and stays high.",
    "w06-clustered-bursts": "Demand flips between calm and busy spells.",
    "w07-long-sessions": "More people keep their browser for a long time.",
    "w08-mixed-profiles": "Standard and heavy browsers share the machines.",
    "w09-dwell-shift": "Sessions become longer partway through.",
    "w10-quiet-hours": "No organic demand at night, then a busy morning.",
    "w11-slow-failing-boots": "Periods when browsers start slowly or fail.",
    "w12-capacity-cap": "More demand than the machines can hold.",
    "w13-telemetry-defects": "The autoscaler's own measurements arrive late.",
    "w14-combined": "Cycles, set-time jobs and surges together.",
    "w15-unseen": "A new mix that no policy had been compared on.",
}
CONDITIONS = {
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


def interval(text: str) -> list[float] | None:
    return None if text.startswith("n/a") else percents(text)[:3]


def final() -> list[dict[str, object]]:
    path = RESULTS / "final-test.md"
    costs: dict[str, dict[str, tuple[float, float]]] = {}
    for row in tables(path, "Every policy")[0]:
        costs.setdefault(row["Scenario"], {})[row["Policy"]] = (
            float(row["Cost (USD)"]),
            float(row["Cost above cold start"]),
        )
    rows = []
    for heading in ("Primary", "Other", "Unseen"):
        for row in tables(path, heading)[0]:
            name = row["Scenario"]
            sides: dict[str, object] = {}
            for role, share in (("Conventional", "Within 1 s"), ("Predictive", "Within 1 s 2")):
                total, extra = costs[name][row[role]]
                sides[role.lower()] = {
                    "policy": row[role],
                    "fast": percents(row[share])[0],
                    "total": total,
                    "extra": extra,
                }
            rows.append(
                {
                    "id": name,
                    "name": NAMES[name],
                    "story": STORIES[name],
                    "main": heading == "Primary",
                    "tuned": interval(row["Change as tuned"]),
                    "equal": interval(row["Change at equal service"]),
                    "bill": percents(row["Change in total cost"])[0],
                    "finding": row["Finding"],
                    **sides,
                }
            )
    return sorted(rows, key=lambda r: str(r["id"]))


def sensitivity() -> dict[str, list[dict[str, object]]]:
    return {
        name: [
            {
                "name": CONDITIONS[re.sub("[†‡]", "", row["Condition"])],
                "tuned": interval(row["Change as tuned"]),
                "equal": interval(row["Change at equal service"]),
                "finding": row["Finding"],
            }
            for row in tables(RESULTS / "sensitivity.md", name)[0]
        ]
        for name in ("w04-random-pulses", "w14-combined", "w03-scheduled-batches", "w02-seasonal")
    }


def browser() -> dict[str, list[float]]:
    """Median, 5th and 95th percentile of the wait, in seconds."""
    found = {}
    for line in (RESULTS / "browser-starts.md").read_text().splitlines():
        if line.startswith("| Request to page ready"):
            condition = line.split("|")[2].strip()
            found[condition] = [float(n) for n in re.findall(r"\d+\.\d+", line)[:3]]
    return found


def markdown(source: str, folder: str) -> tuple[str, list[tuple[int, str, str]]]:
    """Render one document. Links to published documents point at their pages."""
    pages = {
        (ROOT / "docs" / path).resolve(): f"{page}.html"
        for group in LIBRARY.values()
        for page, _, path in group
    }
    parser = MarkdownIt("commonmark", {"html": False}).enable("table")
    tokens = parser.parse(source)
    headings: list[tuple[int, str, str]] = []
    used: dict[str, int] = {}

    def address(link: str) -> str:
        if re.match(r"[a-z]+:|#", link):
            return link
        path, _, anchor = link.partition("#")
        target = (ROOT / "docs" / folder / path).resolve()
        if target in pages:
            return pages[target] + (f"#{anchor}" if anchor else "")
        if not target.exists():
            raise ValueError(f"broken link in {folder}: {link}")
        return f"{REPO}/blob/main/{target.relative_to(ROOT)}"

    def visit(items: list[Token]) -> None:
        for i, token in enumerate(items):
            if token.type == "heading_open":
                words = re.sub(r"[*`]", "", items[i + 1].content)
                slug = re.sub(r"[^a-z0-9 -]", "", words.lower()).strip().replace(" ", "-")
                used[slug] = used.get(slug, -1) + 1
                name = slug + (f"-{used[slug]}" if used[slug] else "")
                token.attrSet("id", name)
                headings.append((int(token.tag[1]), words, name))
            elif token.type == "link_open":
                token.attrSet("href", address(str(token.attrGet("href"))))
            elif token.type == "image":
                file = (ROOT / "docs" / folder / str(token.attrGet("src"))).resolve()
                (OUTPUT / "images").mkdir(exist_ok=True)
                shutil.copy(file, OUTPUT / "images" / file.name)
                token.attrSet("src", f"../images/{file.name}")
                token.attrSet("loading", "lazy")
            visit(token.children or [])

    visit(tokens)
    out = []
    for token in tokens:
        if token.type == "fence" and token.info.strip() == "mermaid":
            name = next(n for words, n in MERMAID.items() if words in token.content)
            out.append(DIAGRAMS[name]())
            continue
        text = parser.renderer.render([token], parser.options, {})
        text = text.replace("<table>", '<div class="scroll"><table>')
        out.append(text.replace("</table>", "</table></div>"))
    return "".join(out), headings


def document(path: str) -> str:
    """Read a document. Report sources may include others and carry layout directives."""
    source = (ROOT / "docs" / path).read_text()

    def include(match: re.Match[str]) -> str:
        words = match[1].split()
        options = dict(word.split("=") for word in words[1:])
        file = ROOT / words[0]
        lines = file.read_text().splitlines()
        if options.get("skip_title"):
            lines = lines[1:]
        text = re.sub(
            r"^(#+ )", "#" * int(options.get("shift", 0)) + r"\1", "\n".join(lines), flags=re.M
        )
        # Relative links are written for the included file's own folder.
        base = "../../" + str(file.parent.relative_to(ROOT / "docs")) + "/"
        return re.sub(r"\]\((?![a-z]+:|#)", f"]({base}", text)

    source = re.sub(r"\{\{include (.+?)\}\}", include, source)
    source = re.sub(r"\{\{title (.+?)\}\}", r"# \1", source)
    source = re.sub(r"\{\{(?:subtitle|byline) (.+?)\}\}", r"\1\n", source)
    return re.sub(r"\{\{(?:contents|pagebreak|landscape)\}\}", "", source)


def head(up: str, version: str, path: str = "") -> str:
    return f"""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; \
style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; font-src 'self'">
<meta property="og:title" content="BrowserPool: a predictive autoscaler for cloud browsers">
<meta property="og:description" content="Keep enough browsers ready. Stop paying for the rest.">
<meta property="og:image" content="https://{ADDRESS}/images/share.png">
<meta property="og:type" content="website">
<meta property="og:url" content="https://{ADDRESS}/{path}">
<link rel="canonical" href="https://{ADDRESS}/{path}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}icon.svg" type="image/svg+xml">
<link rel="preload" href="{up}fonts/archivo.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{up}style.css?v={version}">"""


def bar(up: str, docs: bool = False) -> str:
    links = (
        ("Who it's for", "who"),
        ("How it works", "how"),
        ("Results", "results"),
        ("Try it", "try"),
        ("Challenges", "hard"),
        ("Timeline", "days"),
        ("Questions", "ask"),
    )
    inner = "".join(f'<a href="{up}index.html#{to}">{name}</a>' for name, to in links)
    if not docs:
        inner = inner.replace("index.html#", "#")
    here = ' aria-current="page"' if docs else ""
    return f"""<a class="skip" href="#main">Skip to content</a>
<div class="bar"><div class="wrap"><a class="brand" href="{up or "./"}">{ICON}BrowserPool</a>
<nav aria-label="Main">{inner}<a href="{up}docs/index.html"{here}>Docs</a></nav>
<a class="button" href="{REPO}">Code</a></div></div>"""


def shelves(up: str, current: str = "") -> str:
    out = []
    for group, pages in LIBRARY.items():
        items = "".join(
            f'<li><a href="{up}{page}.html"{" aria-current=page" if page == current else ""}>'
            f"{title}</a></li>"
            for page, title, _ in pages
        )
        out.append(f"<div><h3>{group}</h3><ul>{items}</ul></div>")
    return "".join(out)


def footer(up: str) -> str:
    return f"""<footer class="deep"><div class="wrap"><div class="foot">
<div><a class="brand" href="{up or "./"}">{ICON}BrowserPool</a>
<p class="soft" style="margin-top:14px">An independent research project by \
<a href="https://sharmajai.com">Jai Sharma</a>.</p>
<p><a href="{REPO}">Source code</a><br><a href="{ZIP}">Download the code (ZIP)</a><br>\
<a href="{REPO}/blob/main/LICENSE">MIT license</a><br>\
<a href="{up}docs/index.html">All documentation</a></p></div>
{shelves(up + "docs/")}</div>
<p class="legal soft">Built by Jai Sharma with AI coding assistance (Claude Code). Jai set the \
direction and approved the plan, tools and final test. Not affiliated with or endorsed by any \
browser provider. This site collects nothing and loads nothing from other sites.</p>
</div></footer>"""


def page(title: str, body: str, version: str, current: str = "") -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} | BrowserPool</title>
<meta name="description" content="{escape(title)} for BrowserPool, a predictive autoscaler.">
{head("../", version, f"docs/{current or 'index'}.html")}
</head>
<body>
{bar("../", docs=True)}
<div class="wrap docs"><div class="side">
<nav aria-label="Documents">{shelves("", current)}</nav></div>
<main id="main"><article>{body}</article></main></div>
{footer("../")}
</body>
</html>
"""


def library(version: str) -> None:
    folder = OUTPUT / "docs"
    folder.mkdir(exist_ok=True)
    cards = []
    downloads = dict(zip((p for p, _, _ in LIBRARY["Reports"]), REPORT_FILES, strict=True))
    for group, pages in LIBRARY.items():
        items = []
        for name, title, path in pages:
            source = document(path)
            body, headings = markdown(source, str((ROOT / "docs" / path).parent))
            contents = [(words, slug) for level, words, slug in headings if level == 2]
            if name in downloads:
                contents = [(words, slug) for level, words, slug in headings if level <= 2][1:]
                link = f'<a href="../reports/{downloads[name]}.docx" download>Download for Word</a>'
                body = body.replace("</h1>", f'</h1><p class="download">{link}</p>', 1)
            if len(contents) > 3:
                links = "".join(f'<li><a href="#{s}">{escape(w)}</a></li>' for w, s in contents)
                block = (
                    f"<details><summary>On this page</summary><ul class=toc>{links}</ul></details>"
                )
                body = body.replace("</h1>", f"</h1>{block}", 1)
            (folder / f"{name}.html").write_text(page(title, body, version, name))
            items.append(f'<li><a href="{name}.html">{title}</a></li>')
        cards.append(f"<h2>{group}</h2><ul>{''.join(items)}</ul>")
    intro = (
        "<h1>Documentation</h1><p>Every report, design decision, experiment and result table. "
        "Start with the simple guide, or the architecture if you are an engineer.</p>"
    )
    (folder / "index.html").write_text(page("Documentation", intro + "".join(cards), version))


def main() -> None:
    results = final()
    week = json.loads((SITE / "challenge.json").read_text())
    platform = load_scenario(ROOT / "configs" / "scenarios" / "w04-random-pulses.yaml").simulator
    data = {
        "names": NAMES,
        "stories": STORIES,
        "final": results,
        "sensitivity": sensitivity(),
        "browser": browser(),
        "challenge": week,
        "replay": json.loads((SITE / "replay.json").read_text()),
        "sizing": {
            "interval_s": platform.decision_interval_s,
            "margin_s": PoolSettings(0).dispatch_margin_us / US,
        },
    }
    surges = week["scenarios"]["w04-random-pulses"]
    base = surges["fixed"][0]["cost"]
    enough = next(r for r in surges["fixed"] if r["fast"] >= 0.99)
    text = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    assets = [SITE / "style.css", SITE / "app.js"]
    version = hashlib.sha256(b"".join(f.read_bytes() for f in assets)).hexdigest()[:8]
    tests = json.loads((ROOT / "docs" / "reports" / "data" / "tests.json").read_text())
    fields = {
        "head": head("", version),
        "bar": bar(""),
        "footer": footer(""),
        "repo": REPO,
        "zip": ZIP,
        "version": version,
        "tests": str(max(tests.values())),
        "decisions": str((ROOT / "docs" / "DECISIONS.md").read_text().count("\n## ADR-")),
        "fixedtimes": f"{(enough['cost'] - base) / (surges['predictive']['cost'] - base):.1f}",
        **{f"diagram:{name}": draw() for name, draw in DIAGRAMS.items()},
    }
    for row in results:
        for key in ("tuned", "bill"):
            value = row[key]
            number = value[0] if isinstance(value, list) else value
            assert isinstance(number, float)  # noqa: S101
            fields[f"{str(row['id'])[:3]}.{key}"] = f"{abs(number):.1f}%"
    for name, scenario in (("low", "w03-scheduled-batches"), ("high", "w04-random-pulses")):
        saved = next(row["bill"] for row in results if row["id"] == scenario)
        assert isinstance(saved, float)  # noqa: S101
        fields[f"save.{name}"] = f"{round(abs(saved) * 10) * 1000:,}"
    html = (SITE / "index.html").read_text().replace("/*DATA*/", text)
    html = re.sub(r"\{\{([a-z0-9:.]+)\}\}", lambda m: fields[m[1]], html)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name in ("fonts", "images", "reports"):
        (OUTPUT / name).mkdir(exist_ok=True)
    (OUTPUT / "index.html").write_text(html)
    for file in (*assets, SITE / "404.html"):
        shutil.copy(file, OUTPUT / file.name)
    for file in (SITE / "fonts").iterdir():
        shutil.copy(file, OUTPUT / "fonts" / file.name)
    shutil.copy(ROOT / "docs" / "images" / "dashboard.png", OUTPUT / "images" / "dashboard.png")
    if (SITE / "share.png").exists():
        shutil.copy(SITE / "share.png", OUTPUT / "images" / "share.png")
    for name in REPORT_FILES:
        shutil.copy(ROOT / "docs" / "reports" / f"{name}.docx", OUTPUT / "reports")
    icon = ICON.replace(" aria-hidden", ' xmlns="http://www.w3.org/2000/svg" aria-hidden')
    (OUTPUT / "icon.svg").write_text(icon)
    (OUTPUT / ".nojekyll").touch()
    (OUTPUT / "CNAME").write_text(ADDRESS + "\n")
    (OUTPUT / "robots.txt").write_text(f"User-agent: *\nSitemap: https://{ADDRESS}/sitemap.xml\n")
    library(version)
    pages = ["", *(f"docs/{p.name}" for p in sorted((OUTPUT / "docs").glob("*.html")))]
    urls = "".join(f"<url><loc>https://{ADDRESS}/{p}</loc></url>" for p in pages)
    (OUTPUT / "sitemap.xml").write_text(
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n'
    )
    size = sum(f.stat().st_size for f in OUTPUT.rglob("*") if f.is_file())
    print(f"{OUTPUT.name}: {len(pages)} pages, {size:,} bytes")


if __name__ == "__main__":
    main()
