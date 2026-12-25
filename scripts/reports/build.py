"""Build the Word reports from their Markdown sources, using only the standard library.

Supported Markdown: headings, paragraphs, bold, italic, code, links, lists, tables, quotes,
code blocks and images. Extra lines: {{include PATH figures=a,b}}, {{landscape}},
{{portrait}}, {{contents}} and {{pagebreak}}.
"""

# Drawing coordinates and XML are easier to check on one line.
# ruff: noqa: E501

import re
import struct
import zipfile
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "docs" / "reports"
SOURCE, FIGURES = REPORTS / "source", REPORTS / "figures"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
DIAGRAMS = {
    "system": "Components and the flow of information.",
    "lifecycle": "Browser lifecycle. A busy browser never becomes ready again.",
    "fallback": "Decision path when a forecast cannot be trusted.",
}
PORTRAIT, LANDSCAPE = 9720, 13320
"""Text widths in twentieths of a point: US Letter with 0.875 and 0.75 inch side margins."""
ARIAL = '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Arial" w:cs="Arial"/>'
INLINE = re.compile(
    r"(`[^`]+`)|(\*\*.+?\*\*)|(?<![\w*])(\*[^*\s][^*]*\*)(?!\w)|(!?\[[^\]]*\]\([^)]+\))"
)


def attribute(text: str) -> str:
    return escape(text, quote=True)


@dataclass
class Document:
    title: str
    body: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    images: list[Path] = field(default_factory=list)
    headings: list[tuple[int, str, str]] = field(default_factory=list)
    lists: int = 0
    wide: bool = False
    contents_at: int | None = None

    @property
    def width(self) -> int:
        return LANDSCAPE if self.wide else PORTRAIT

    # Text

    def run(self, text: str, style: str = "", *, bold: bool = False, italic: bool = False) -> str:
        look = f'<w:rStyle w:val="{style}"/>' if style else ""
        look += "<w:b/>" if bold else ""
        look += "<w:i/>" if italic else ""
        look = f"<w:rPr>{look}</w:rPr>" if look else ""
        return f'<w:r>{look}<w:t xml:space="preserve">{escape(text, quote=False)}</w:t></w:r>'

    def inline(self, text: str, *, bold: bool = False, italic: bool = False) -> str:
        out, at = [], 0
        for match in INLINE.finditer(text):
            out.append(self.run(text[at : match.start()], bold=bold, italic=italic))
            at = match.end()
            code, strong, slanted, link = match.groups()
            if code:
                out.append(self.run(code[1:-1], "CodeText", bold=bold))
            elif strong:
                out.append(self.inline(strong[2:-2], bold=True, italic=italic))
            elif slanted:
                out.append(self.inline(slanted[1:-1], bold=bold, italic=True))
            elif link:
                name, target = link[1:-1].split("](", 1)
                if target.startswith("http"):
                    self.links.append(target)
                    inside = self.run(name.strip("`"), "Hyperlink")
                    out.append(f'<w:hyperlink r:id="link{len(self.links)}">{inside}</w:hyperlink>')
                else:  # A path inside the repository means nothing in a separate file.
                    out.append(self.inline(name, bold=bold, italic=italic))
        out.append(self.run(text[at:], bold=bold, italic=italic))
        return "".join(part for part in out if '"preserve"></w:t>' not in part or len(part) > 80)

    def paragraph(self, text: str, style: str = "", extra: str = "") -> None:
        name = f'<w:pStyle w:val="{style}"/>' if style else ""
        self.body.append(f"<w:p><w:pPr>{name}{extra}</w:pPr>{self.inline(text)}</w:p>")

    def heading(self, level: int, text: str) -> None:
        level = min(level, 4)
        mark = f"h{len(self.headings) + 1}"
        self.headings.append((level, re.sub(r"[`*]", "", text), mark))
        number = len(self.headings)
        self.body.append(
            f'<w:p><w:pPr><w:pStyle w:val="Heading{level}"/></w:pPr>'
            f'<w:bookmarkStart w:id="{number}" w:name="{mark}"/>{self.inline(text)}'
            f'<w:bookmarkEnd w:id="{number}"/></w:p>'
        )

    # Blocks

    def item(self, text: str, depth: int, number: int | None) -> None:
        extra = f'<w:numPr><w:ilvl w:val="{depth}"/><w:numId w:val="{number or 1}"/></w:numPr>'
        self.paragraph(text, "ListParagraph", extra)

    def code(self, lines: list[str]) -> None:
        for i, line in enumerate(lines):
            last = i == len(lines) - 1
            spacing = f'<w:spacing w:before="0" w:after="{160 if last else 0}"/>'
            self.body.append(
                f'<w:p><w:pPr><w:pStyle w:val="CodeBlock"/>{spacing}</w:pPr>{self.run(line)}</w:p>'
            )

    def image(self, path: Path, caption: str) -> None:
        width, height = struct.unpack(">II", path.read_bytes()[16:24])
        self.images.append(path)
        number = len(self.images)
        across = self.width * 635
        down = across * height // width
        name = attribute(re.sub(r"[`*]", "", caption))
        self.body.append(
            '<w:p><w:pPr><w:pStyle w:val="Figure"/></w:pPr><w:r><w:drawing>'
            f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{across}" '
            f'cy="{down}"/><wp:docPr id="{number}" name="Figure {number}" descr="{name}"/>'
            f'<a:graphic><a:graphicData uri="{PIC}"><pic:pic><pic:nvPicPr>'
            f'<pic:cNvPr id="{number}" name="{path.name}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="image{number}"/><a:stretch><a:fillRect/></a:stretch>'
            f'</pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{across}" '
            f'cy="{down}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
            "</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"
        )
        self.paragraph(f"**Figure {number}.** {caption}", "Caption")

    def table(self, rows: list[list[str]]) -> None:
        columns = len(rows[0])
        plain = [[re.sub(r"[`*]|\]\([^)]*\)|\[", "", cell) for cell in row] for row in rows]
        # Share the width by typical text length, but keep the longest word in one piece.
        # Long texts give up space first, until every word fits.
        need: list[int] = []
        for cap in range(46, 8, -2):
            need = []
            for i in range(columns):
                texts = [row[i] for row in plain]
                word = max(len(w) for text in texts for w in (text.split() or [""]))
                need.append(max(min(max(len(t) for t in texts), cap), word, 4) + 2)
            if sum(need) <= self.width / 88:
                break
        widths = [self.width * n // sum(need) for n in need]
        widths[-1] += self.width - sum(widths)
        style = "TableSmall" if columns > 6 else "TableText"
        out = [
            f'<w:tbl><w:tblPr><w:tblStyle w:val="Report"/><w:tblW w:w="{self.width}" '
            'w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblLook w:val="0020" w:firstRow="1"/>'
            f"</w:tblPr><w:tblGrid>{''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)}"
            "</w:tblGrid>"
        ]
        for r, row in enumerate(rows):
            header = "<w:tblHeader/>" if r == 0 else ""
            out.append(f"<w:tr><w:trPr><w:cantSplit/>{header}</w:trPr>")
            for cell, width in zip(row, widths, strict=True):
                shade = '<w:shd w:val="clear" w:color="auto" w:fill="E8F1FC"/>' if r == 0 else ""
                out.append(
                    f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shade}</w:tcPr><w:p>'
                    f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>{self.inline(cell, bold=r == 0)}'
                    "</w:p></w:tc>"
                )
            out.append("</w:tr>")
        self.body.append("".join(out) + "</w:tbl>")
        self.body.append('<w:p><w:pPr><w:pStyle w:val="AfterTable"/></w:pPr></w:p>')

    def section(self) -> str:
        wide, high, side = (15840, 12240, 1260) if self.wide else (12240, 15840, 1260)
        turn = ' w:orient="landscape"' if self.wide else ""
        return (
            '<w:sectPr><w:footerReference w:type="default" r:id="footer"/>'
            f'<w:pgSz w:w="{wide}" w:h="{high}"{turn}/><w:pgMar w:top="1200" w:right="{side}" '
            f'w:bottom="1100" w:left="{side}" w:header="600" w:footer="500" w:gutter="0"/>'
            "</w:sectPr>"
        )

    def turn(self, wide: bool) -> None:
        if wide != self.wide:
            self.body.append(f"<w:p><w:pPr>{self.section()}</w:pPr></w:p>")
            self.wide = wide

    # Markdown

    def read(self, text: str, base: Path, shift: int = 0, figures: tuple[str, ...] = ()) -> None:
        lines = text.splitlines()
        waiting = list(figures)
        numbering = 1
        i = 0
        while i < len(lines):
            line = lines[i]
            i += 1
            if not line.strip():
                # A list ends at a blank line unless another numbered item follows.
                following = next((n for n in lines[i:] if n.strip()), "")
                if not re.match(r"\s*\d+\. |\s+- ", following):
                    numbering = 1
            elif line.startswith("```"):
                block = []
                while not lines[i].startswith("```"):
                    block.append(lines[i])
                    i += 1
                i += 1
                if line.startswith("```mermaid"):
                    if waiting:
                        name = waiting.pop(0)
                        self.image(FIGURES / f"{name}.png", DIAGRAMS[name])
                else:
                    self.code(block)
            elif line.startswith("<!--"):
                continue
            elif match := re.match(r"\{\{(\w+)\s*(.*?)\}\}", line):
                self.command(match[1], match[2].split())
            elif match := re.match(r"(#+) (.*)", line):
                self.heading(len(match[1]) + shift, match[2])
            elif match := re.match(r"!\[(.*)\]\((.+)\)$", line):
                self.image(base / match[2], match[1])
            elif line.startswith("|"):
                rows = [line]
                while i < len(lines) and lines[i].startswith("|"):
                    rows.append(lines[i])
                    i += 1
                cells = [[c.strip() for c in row.strip().strip("|").split("|")] for row in rows]
                self.table([row for row in cells if not set("".join(row)) <= set("-: ")])
            elif line.startswith(">"):
                self.paragraph(line[1:].strip(), "Callout")
            elif match := re.match(r"(\s*)(-|\d+\.) (.*)", line):
                ordered = match[2] != "-"
                depth = 1 if len(match[1]) >= 2 else 0
                if ordered and numbering == 1:
                    self.lists += 1
                    numbering = 1 + self.lists
                self.item(match[3], depth, numbering if ordered else None)
            else:
                paragraph = [line]
                while i < len(lines) and re.match(r"[^\s#|>`!{-]", lines[i]):
                    if re.match(r"\d+\. ", lines[i]):
                        break
                    paragraph.append(lines[i])
                    i += 1
                self.paragraph(" ".join(paragraph))

    def command(self, name: str, words: list[str]) -> None:
        if name == "include":
            options = dict(word.split("=", 1) for word in words[1:])
            path = ROOT / words[0]
            figures = tuple(options["figures"].split(",")) if "figures" in options else ()
            text = path.read_text()
            if "skip_title" in options:
                text = re.sub(r"\A# .*\n", "", text)
            self.read(text, path.parent, int(options.get("shift", 1)), figures)
        elif name in ("landscape", "portrait"):
            self.turn(name == "landscape")
        elif name == "contents":
            self.contents_at = len(self.body)
        elif name == "pagebreak":
            self.body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        elif name in ("title", "subtitle", "byline"):
            self.paragraph(" ".join(words), name.title())
        else:
            raise ValueError(f"unknown command {name}")

    def contents(self) -> list[str]:
        """A real Word contents field, already filled in with links to each heading."""
        shown = [h for h in self.headings if h[0] <= 2]
        out = [f'<w:p><w:pPr><w:pStyle w:val="ContentsTitle"/></w:pPr>{self.run("Contents")}</w:p>']
        for n, (level, text, mark) in enumerate(shown):
            begin = (
                '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText '
                'xml:space="preserve"> TOC \\o "1-2" \\n \\h \\z </w:instrText></w:r>'
                '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            )
            end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
            out.append(
                f'<w:p><w:pPr><w:pStyle w:val="TOC{level}"/></w:pPr>{begin if n == 0 else ""}'
                f'<w:hyperlink w:anchor="{mark}">{self.run(text)}</w:hyperlink>'
                f"{end if n == len(shown) - 1 else ''}</w:p>"
            )
        return out

    # Package

    def save(self, path: Path) -> None:
        body = list(self.body)
        if self.contents_at is not None:
            body[self.contents_at : self.contents_at] = self.contents()
        spaces = f'xmlns:w="{W}" xmlns:r="{R}" xmlns:wp="{WP}" xmlns:a="{A}" xmlns:pic="{PIC}"'
        document = f"{HEAD}<w:document {spaces}><w:body>{''.join(body)}{self.section()}</w:body></w:document>"
        kind = R
        relations = [
            f'<Relationship Id="{name}" Type="{kind}/{what}" Target="{target}"/>'
            for name, what, target in (
                ("styles", "styles", "styles.xml"),
                ("numbering", "numbering", "numbering.xml"),
                ("settings", "settings", "settings.xml"),
                ("footer", "footer", "footer1.xml"),
            )
        ]
        relations += [
            f'<Relationship Id="link{n}" Type="{kind}/hyperlink" Target="{attribute(target)}" '
            'TargetMode="External"/>'
            for n, target in enumerate(self.links, 1)
        ]
        files = {image: f"media/{image.name}" for image in self.images}
        relations += [
            f'<Relationship Id="image{n}" Type="{kind}/image" Target="{files[image]}"/>'
            for n, image in enumerate(self.images, 1)
        ]
        main = "application/vnd.openxmlformats-officedocument.wordprocessingml"
        parts = {
            "[Content_Types].xml": f'{HEAD}<Types xmlns="{PACKAGE}/content-types">'
            '<Default Extension="rels" ContentType='
            '"application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="png" ContentType="image/png"/>'
            f'<Override PartName="/word/document.xml" ContentType="{main}.document.main+xml"/>'
            + "".join(
                f'<Override PartName="/word/{part}.xml" ContentType="{main}.{what}+xml"/>'
                for part, what in (
                    ("styles", "styles"),
                    ("numbering", "numbering"),
                    ("settings", "settings"),
                    ("footer1", "footer"),
                )
            )
            + '<Override PartName="/docProps/core.xml" ContentType='
            '"application/vnd.openxmlformats-package.core-properties+xml"/></Types>',
            "_rels/.rels": f'{HEAD}<Relationships xmlns="{PACKAGE}/relationships">'
            f'<Relationship Id="r1" Type="{R}/officeDocument" Target="word/document.xml"/>'
            f'<Relationship Id="r2" Type="{PACKAGE}/relationships/metadata/core-properties" '
            'Target="docProps/core.xml"/></Relationships>',
            "docProps/core.xml": f"{HEAD}<cp:coreProperties xmlns:cp="
            f'"{PACKAGE}/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f"<dc:title>{escape(self.title)}</dc:title><dc:creator>Jai Sharma</dc:creator>"
            "</cp:coreProperties>",
            "word/document.xml": document,
            "word/_rels/document.xml.rels": f"{HEAD}<Relationships "
            f'xmlns="{PACKAGE}/relationships">{"".join(relations)}</Relationships>',
            "word/styles.xml": styles(),
            "word/numbering.xml": numbering(self.lists),
            "word/settings.xml": f'{HEAD}<w:settings xmlns:w="{W}"><w:compat><w:compatSetting '
            'w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" '
            'w:val="15"/></w:compat></w:settings>',
            "word/footer1.xml": f'{HEAD}<w:ftr xmlns:w="{W}"><w:p><w:pPr><w:pStyle '
            f'w:val="Footer"/></w:pPr>{self.run(self.title + "  |  Page ")}'
            '<w:fldSimple w:instr=" PAGE "><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:ftr>',
        }
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
            # Fixed times keep rebuilt files identical.
            for name, content in parts.items():
                package.writestr(zipfile.ZipInfo(name), content, zipfile.ZIP_DEFLATED)
            for image, name in files.items():
                package.writestr(zipfile.ZipInfo(f"word/{name}"), image.read_bytes())


def styles() -> str:
    def style(
        name: str, title: str, paragraph: str = "", text: str = "", base: str = "Normal"
    ) -> str:
        based = f'<w:basedOn w:val="{base}"/>' if base else ""
        return (
            f'<w:style w:type="paragraph" w:styleId="{name}"><w:name w:val="{title}"/>{based}'
            f"<w:qFormat/><w:pPr>{paragraph}</w:pPr><w:rPr>{text}</w:rPr></w:style>"
        )

    def font(size: float, color: str = "191919", *, bold: bool = False) -> str:
        heavy = "<w:b/>" if bold else ""
        return f'{heavy}<w:color w:val="{color}"/><w:sz w:val="{round(size * 2)}"/>'

    def gap(before: int, after: int, line: int = 276) -> str:
        return (
            f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>'
        )

    keep = "<w:keepNext/><w:keepLines/>"
    mono = '<w:rFonts w:ascii="Menlo" w:hAnsi="Menlo" w:cs="Menlo"/>'
    edge = '<w:left w:val="single" w:sz="24" w:space="10" w:color="257DE0"/>'
    grid = "".join(
        f'<w:{side} w:val="single" w:sz="4" w:space="0" w:color="D5D9E0"/>'
        for side in ("top", "bottom", "insideH")
    )
    return (
        f'{HEAD}<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>{ARIAL}'
        '<w:sz w:val="22"/>'
        '<w:lang w:val="en-US"/></w:rPr></w:rPrDefault><w:pPrDefault/></w:docDefaults>'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>'
        f"<w:qFormat/><w:pPr>{gap(0, 140)}</w:pPr><w:rPr>{ARIAL}</w:rPr></w:style>"
        + style("Title", "Title", gap(1800, 160, 240), font(34, bold=True))
        + style("Subtitle", "Subtitle", gap(0, 360), font(15, "5F5F5F"))
        + style("Byline", "Byline", gap(0, 360), font(11, "5F5F5F"))
        + style(
            "Heading1",
            "heading 1",
            keep + gap(480, 160, 252) + '<w:outlineLvl w:val="0"/>',
            font(20, "1757AC", bold=True),
        )
        + style(
            "Heading2",
            "heading 2",
            keep + gap(320, 110, 252) + '<w:outlineLvl w:val="1"/>',
            font(15, bold=True),
        )
        + style(
            "Heading3",
            "heading 3",
            keep + gap(240, 80, 252) + '<w:outlineLvl w:val="2"/>',
            font(12.5, bold=True),
        )
        + style(
            "Heading4",
            "heading 4",
            keep + gap(200, 60, 252) + '<w:outlineLvl w:val="3"/>',
            font(11, "5F5F5F", bold=True),
        )
        + style("ListParagraph", "List Paragraph", gap(0, 80))
        + style("Figure", "Figure", "<w:keepNext/>" + gap(160, 60, 240))
        + style("Caption", "caption", gap(0, 260), font(9.5, "5F5F5F"))
        + style("TableText", "Table Text", gap(50, 50, 252), font(9.5))
        + style("TableSmall", "Table Small", gap(30, 30, 240), font(7.5))
        + style("AfterTable", "After Table", gap(0, 120, 240), font(4))
        + style(
            "Callout",
            "Callout",
            f"<w:keepLines/><w:pBdr>{edge}</w:pBdr>"
            '<w:shd w:val="clear" w:color="auto" w:fill="E8F1FC"/>'
            + gap(160, 220)
            + '<w:ind w:left="240" w:right="120"/>',
        )
        + style(
            "CodeBlock",
            "Code Block",
            '<w:shd w:val="clear" w:color="auto" w:fill="F3F4F6"/>' + gap(0, 0, 252),
            mono + font(8.5),
        )
        + style("Footer", "footer", gap(0, 0, 240), font(8.5, "5F5F5F"))
        + style(
            "ContentsTitle",
            "Contents Title",
            keep + gap(480, 160, 252),
            font(20, "1757AC", bold=True),
        )
        + style("TOC1", "toc 1", gap(100, 30, 252), "<w:b/>")
        + style("TOC2", "toc 2", gap(0, 20, 252) + '<w:ind w:left="300"/>', font(10))
        + '<w:style w:type="character" w:styleId="CodeText"><w:name w:val="Code Text"/><w:rPr>'
        f'{mono}<w:sz w:val="18"/></w:rPr></w:style><w:style w:type="character" '
        'w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:rPr><w:color w:val="1757AC"/>'
        '<w:u w:val="single"/></w:rPr></w:style><w:style w:type="table" w:default="1" '
        'w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblInd w:w="0" '
        'w:type="dxa"/><w:tblCellMar><w:left w:w="80" w:type="dxa"/><w:right w:w="80" '
        'w:type="dxa"/></w:tblCellMar></w:tblPr></w:style><w:style w:type="table" '
        'w:styleId="Report"><w:name w:val="Report"/><w:basedOn w:val="TableNormal"/><w:tblPr>'
        f"<w:tblBorders>{grid}</w:tblBorders></w:tblPr></w:style></w:styles>"
    )


def numbering(lists: int) -> str:
    def level(depth: int, shape: str, text: str) -> str:
        left = 420 + 400 * depth
        return (
            f'<w:lvl w:ilvl="{depth}"><w:start w:val="1"/><w:numFmt w:val="{shape}"/>'
            f'<w:lvlText w:val="{text}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{left}" '
            'w:hanging="300"/></w:pPr></w:lvl>'
        )

    def kind(number: int, levels: str) -> str:
        return (
            f'<w:abstractNum w:abstractNumId="{number}"><w:multiLevelType w:val="hybridMultilevel"/>'
            f"{levels}</w:abstractNum>"
        )

    bullets = kind(0, level(0, "bullet", "•") + level(1, "bullet", "–"))  # noqa: RUF001
    ordered = "".join(
        kind(n, level(0, "decimal", "%1.") + level(1, "lowerLetter", "%2."))
        for n in range(1, lists + 1)
    )
    uses = "".join(
        f'<w:num w:numId="{n + 1}"><w:abstractNumId w:val="{n}"/></w:num>' for n in range(lists + 1)
    )
    return f'{HEAD}<w:numbering xmlns:w="{W}">{bullets}{ordered}{uses}</w:numbering>'


def build(source: Path) -> Path:
    text = source.read_text()
    title = re.search(r"\{\{title (.+?)\}\}", text)
    document = Document(title[1] if title else source.stem)
    document.read(text, source.parent)
    path = REPORTS / f"{source.stem}.docx"
    document.save(path)
    print(
        f"{path.relative_to(ROOT)}: {len(document.images)} figures, {path.stat().st_size:,} bytes"
    )
    return path


if __name__ == "__main__":
    for one in sorted(SOURCE.glob("*.md")):
        build(one)
