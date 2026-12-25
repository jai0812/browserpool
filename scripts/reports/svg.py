"""Draw simple charts and diagrams as SVG, and turn them into PNG files with Chrome."""

import subprocess
import tempfile
from collections.abc import Sequence
from html import escape
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
INK, SOFT, GRID, PALE = "#191919", "#5f5f5f", "#e3e3e3", "#f3f4f6"
BLUE, ORANGE, AQUA, GREY = "#257de0", "#f47230", "#00b894", "#b9bdc4"
PALE_BLUE, PALE_ORANGE, PALE_AQUA = "#e8f1fc", "#fdeee6", "#e2f6f1"
Point = tuple[float, float]


class Canvas:
    """A drawing with a title that states the finding and a line that says what is shown."""

    def __init__(self, width: int, height: int, title: str, note: str) -> None:
        self.width, self.height = width, height
        self.parts: list[str] = []
        self.text(24, 36, title, size=23, bold=True)
        self.text(24, 62, note, size=15, color=SOFT)

    def text(
        self,
        x: float,
        y: float,
        words: str,
        *,
        size: int = 15,
        color: str = INK,
        bold: bool = False,
        anchor: str = "start",
    ) -> None:
        weight = 600 if bold else 400
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(words)}</text>'
        )

    def rect(
        self, x: float, y: float, w: float, h: float, fill: str, r: float = 0, edge: str = "none"
    ) -> None:
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" '
            f'rx="{r}" fill="{fill}" stroke="{edge}" stroke-width="1.5"/>'
        )

    def line(
        self, points: Sequence[Point], color: str = GRID, width: float = 1, dash: str = ""
    ) -> None:
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        self.parts.append(
            f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-dasharray="{dash}" stroke-linejoin="round" stroke-linecap="round"/>'
        )

    def area(self, points: Sequence[Point], base: float, color: str, opacity: float = 0.15) -> None:
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        first, last = points[0][0], points[-1][0]
        self.parts.append(
            f'<polygon points="{first:.1f},{base:.1f} {path} {last:.1f},{base:.1f}" '
            f'fill="{color}" opacity="{opacity}"/>'
        )

    def dot(self, x: float, y: float, color: str, r: float = 6) -> None:
        self.parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" '
            'stroke="#fff" stroke-width="2"/>'
        )

    def arrow(self, points: Sequence[Point], label: str = "", at: Point | None = None) -> None:
        self.line(points, SOFT, 2)
        (x0, y0), (x1, y1) = points[-2], points[-1]
        length = max(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5, 1e-9)
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        left = (x1 - 11 * ux - 6 * uy, y1 - 11 * uy + 6 * ux)
        right = (x1 - 11 * ux + 6 * uy, y1 - 11 * uy - 6 * ux)
        self.parts.append(
            f'<polygon points="{x1:.1f},{y1:.1f} {left[0]:.1f},{left[1]:.1f} '
            f'{right[0]:.1f},{right[1]:.1f}" fill="{SOFT}"/>'
        )
        if label and at:
            self.text(*at, label, size=14, color=SOFT, anchor="middle")

    def box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        lines: Sequence[str] = (),
        fill: str = PALE_BLUE,
        edge: str = BLUE,
    ) -> None:
        self.rect(x, y, w, h, fill, 9, edge)
        top = y + h / 2 - (len(lines) * 19) / 2 + 6
        self.text(x + w / 2, top, title, size=16, bold=True, anchor="middle")
        for i, words in enumerate(lines):
            self.text(x + w / 2, top + 20 + 19 * i, words, size=14, color=SOFT, anchor="middle")

    def legend(self, x: float, y: float, items: Sequence[tuple[str, str]]) -> None:
        for name, color in items:
            self.rect(x, y - 11, 13, 13, color, 3)
            self.text(x + 20, y, name, size=15, color=SOFT)
            x += 46 + 7.6 * len(name)

    def svg(self) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" '
            f'height="{self.height}" font-family="Helvetica Neue, Arial, sans-serif">'
            f'<rect width="100%" height="100%" fill="#fff"/>{"".join(self.parts)}</svg>'
        )

    def save(self, path: Path) -> None:
        """Write a PNG at twice the drawing size."""
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "chart.html"
            page.write_text(f'<body style="margin:0">{self.svg()}</body>')
            subprocess.run(  # noqa: S603
                [
                    CHROME,
                    "--headless=new",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    "--force-device-scale-factor=2",
                    f"--user-data-dir={folder}/profile",
                    f"--window-size={self.width},{self.height}",
                    f"--screenshot={path.resolve()}",
                    page.as_uri(),
                ],
                check=True,
                capture_output=True,
                timeout=60,
            )
