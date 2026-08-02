"""
Standalone resume PDF generator.
Uses Garamond (regular 10.5pt body, bold 11pt section headers, bold 16pt name,
bold 11.5pt project titles) when available.

Renders Name -> Contact -> dynamic sections from input/input_resume.json.
Uses a running Y cursor; fails if content overflows a single letter page.

Usage:
    python resume_generator/generator.py
    python -m resume_generator.generator
"""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path
from typing import Any

from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

logger = logging.getLogger(__name__)

W, H = letter
# Horizontal: left margin, right edge, bullet column
LEFT = 43.2
RIGHT = 569.0
PAGE_RIGHT = 570.9
BULLET_X = 43.9
BULLET_TEXT_X = 57.4
BULLET_RADIUS = 2.05  # "●" drawn as a disc; no available font has U+25CF
# Font sizes (matched to input/resume.pdf effective sizes)
SIZE_NAME = 16
SIZE_HEADER = 11
SIZE_PROJECT = 11.5
SIZE_BODY = 10.5
SIZE_PIPE = 9.0
LINE_HEIGHT = SIZE_BODY * 1.22
# Space between end of section content and next section heading
SECTION_END_SMALL = 4.0 * 3  # 12.0
SECTION_END_LARGE = 6.0 * 1.5  # 9.0
# Space within section header (heading to line, line to content)
SECTION_HEADER_TO_LINE = 2.5
SECTION_LINE_TO_CONTENT = 8.0
BOTTOM_MARGIN = 32.0
LINK_COLOR = HexColor("#1155CC")
HEADING_COLOR = HexColor("#404040")
PIPE_COLOR = HexColor("#666666")

# Font names: set by _register_fonts() to Garamond* (TTF) or Helvetica (built-in)
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_ITALIC = "Helvetica-Oblique"

_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_FONTS_DIR = _ROOT / "src" / "lib"
_BOLD_SPLIT = re.compile(r"(\*\*.+?\*\*)")
_LINK_SPLIT = re.compile(r"(\[[^\]]+\]\([^)]+\))")
_LINK_PARTS = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def _find_font_paths(base_dir: Path) -> tuple[Path | None, Path | None, Path | None]:
    """Return (regular, bold, italic) TTF paths. Tries Garamond and EBGaramond filenames."""
    names = [
        ("Garamond-Regular.ttf", "Garamond-Bold.ttf", "Garamond-Italic.ttf"),
        ("EBGaramond-Regular.ttf", "EBGaramond-Bold.ttf", "EBGaramond-Italic.ttf"),
    ]
    for reg, bld, it in names:
        r = base_dir / reg
        b = base_dir / bld
        i = base_dir / it
        if r.exists() and b.exists() and i.exists():
            return r, b, i
    return None, None, None


def _register_fonts(fonts_dir: Path | None = None) -> None:
    """Register Garamond from fonts_dir, then Liberation Serif, else Helvetica."""
    global FONT, FONT_BOLD, FONT_ITALIC
    base = fonts_dir or _DEFAULT_FONTS_DIR
    reg, bld, it = _find_font_paths(base)
    if reg is not None and bld is not None and it is not None:
        try:
            pdfmetrics.registerFont(TTFont("Garamond", str(reg)))
            pdfmetrics.registerFont(TTFont("Garamond-Bold", str(bld)))
            pdfmetrics.registerFont(TTFont("Garamond-Italic", str(it)))
            FONT, FONT_BOLD, FONT_ITALIC = "Garamond", "Garamond-Bold", "Garamond-Italic"
            logger.info("Using Garamond from %s", base)
            return
        except Exception as e:
            logger.warning("Garamond registration failed: %s", e)
    # Fallback: Liberation Serif (Linux)
    lib = [
        Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"),
    ]
    if lib[0].exists():
        try:
            pdfmetrics.registerFont(TTFont("Garamond", str(lib[0])))
            pdfmetrics.registerFont(TTFont("Garamond-Bold", str(lib[1])))
            pdfmetrics.registerFont(TTFont("Garamond-Italic", str(lib[2])))
            FONT, FONT_BOLD, FONT_ITALIC = "Garamond", "Garamond-Bold", "Garamond-Italic"
            logger.info("Using Liberation Serif as Garamond")
            return
        except Exception as e:
            logger.debug("Liberation Serif not used: %s", e)
    logger.info("Using built-in Helvetica (add fonts to %s for Garamond)", base)


def _y(top_y: float) -> float:
    return H - top_y


def _parse_rich_runs(text: str) -> list[tuple[str, bool, str | None]]:
    """Split text with **bold** and [label](url) markers into (segment, is_bold, url) runs."""
    runs: list[tuple[str, bool, str | None]] = []
    for chunk in _LINK_SPLIT.split(text):
        if not chunk:
            continue
        match = _LINK_PARTS.fullmatch(chunk)
        label, url = (match.group(1), match.group(2)) if match else (chunk, None)
        for part in _BOLD_SPLIT.split(label):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**") and len(part) >= 4:
                runs.append((part[2:-2], True, url))
            else:
                runs.append((part, False, url))
    return runs or [("", False, None)]


def _run_width(text: str, bold: bool, size: float) -> float:
    return pdfmetrics.stringWidth(text, FONT_BOLD if bold else FONT, size)


class ResumeOverflowError(ValueError):
    """Raised when resume content does not fit on a single page."""


class ResumeBuilder:
    def __init__(self, filename: str, content: dict[str, Any]):
        self.filename = filename
        self.c = canvas.Canvas(filename, pagesize=letter)
        self.c.setTitle("Resume")
        self.content = content
        self.y = 0.0  # running Y cursor (top-down)

    def _draw_text(self, x: float, top: float, text: str, font: str | None = None, size: float = 10.5, color=black):
        self.c.setFont(font or FONT, size)
        self.c.setFillColor(color)
        self.c.drawString(x, _y(top) - size, text)

    def _draw_right_text(self, top: float, text: str, font: str | None = None, size: float = 10.5, color=black):
        self.c.setFont(font or FONT, size)
        self.c.setFillColor(color)
        self.c.drawRightString(PAGE_RIGHT, _y(top) - size, text)

    def _draw_centered_text(self, top: float, text: str, font: str | None = None, size: float = 10.5, color=black):
        self.c.setFont(font or FONT_BOLD, size)
        self.c.setFillColor(color)
        cx = (LEFT + PAGE_RIGHT) / 2
        self.c.drawCentredString(cx, _y(top) - size, text)

    def _draw_line(self, top: float):
        self.c.setStrokeColor(black)
        self.c.setLineWidth(1.0)
        self.c.line(LEFT, _y(top), RIGHT, _y(top))

    def _draw_link(
        self,
        x: float,
        top: float,
        text: str,
        size: float = 10.5,
        font: str | None = None,
        url: str | None = None,
    ) -> float:
        font = font or FONT
        self.c.setFont(font, size)
        self.c.setFillColor(LINK_COLOR)
        baseline = _y(top) - size
        self.c.drawString(x, baseline, text)
        w = pdfmetrics.stringWidth(text, font, size)
        self.c.setStrokeColor(LINK_COLOR)
        self.c.setLineWidth(1.0)
        self.c.line(x, baseline - 1, x + w, baseline - 1)
        if url:
            self.c.linkURL(url, (x, baseline - 2, x + w, baseline + size), relative=0)
        self.c.setFillColor(black)
        return x + w

    def _draw_two_col(
        self,
        top: float,
        left_text: str,
        right_text: str,
        left_font: str | None = None,
        right_font: str | None = None,
        size: float = 10.5,
        left_color=black,
        right_color=black,
    ):
        # PDF: bold left / regular right by default
        self._draw_text(LEFT, top, left_text, left_font or FONT_BOLD, size, left_color)
        self._draw_right_text(top, right_text, right_font or FONT, size, right_color)

    def _draw_section_header(self, title: str) -> None:
        """Draw a section header with underline and advance self.y."""
        self._draw_text(LEFT, self.y, title, FONT_BOLD, SIZE_HEADER, HEADING_COLOR)
        self.y += SIZE_HEADER + SECTION_HEADER_TO_LINE
        self._draw_line(self.y)
        self.y += SECTION_LINE_TO_CONTENT

    def _draw_contact_line(self, top: float, contact: dict) -> None:
        """Centered contact: blue links, black phone, gray | separators."""
        email = contact.get("email", "")
        mobile = contact.get("mobile", "")
        linkedin = contact.get("linkedin_label", "Linkedin")
        portfolio = contact.get("portfolio_label", "Portfolio")
        github_label = "GitHub"
        handle = contact.get("github_handle", "")

        # Measure total width with mixed fonts/sizes
        pipe = " | "
        pipe_w = pdfmetrics.stringWidth(pipe, FONT, SIZE_PIPE)
        parts_w = (
            pdfmetrics.stringWidth(email, FONT, SIZE_BODY)
            + pipe_w
            + pdfmetrics.stringWidth(mobile, FONT, SIZE_BODY)
            + pipe_w
            + pdfmetrics.stringWidth(linkedin, FONT, SIZE_BODY)
            + pipe_w
            + pdfmetrics.stringWidth(portfolio, FONT, SIZE_BODY)
            + pipe_w
            + pdfmetrics.stringWidth(f"{github_label}: ", FONT, SIZE_BODY)
            + pdfmetrics.stringWidth(handle, FONT, SIZE_BODY)
        )
        cx = (LEFT + PAGE_RIGHT) / 2
        x = cx - parts_w / 2
        baseline = _y(top) - SIZE_BODY

        def draw_pipe(x_pos: float) -> float:
            self.c.setFont(FONT, SIZE_PIPE)
            self.c.setFillColor(PIPE_COLOR)
            # vertically align pipe closer to body baseline
            self.c.drawString(x_pos, baseline + (SIZE_BODY - SIZE_PIPE) * 0.15, pipe)
            return x_pos + pipe_w

        def draw_link_seg(x_pos: float, text: str, url: str | None = None) -> float:
            self.c.setFont(FONT, SIZE_BODY)
            self.c.setFillColor(LINK_COLOR)
            self.c.drawString(x_pos, baseline, text)
            w = pdfmetrics.stringWidth(text, FONT, SIZE_BODY)
            self.c.setStrokeColor(LINK_COLOR)
            self.c.setLineWidth(1.0)
            self.c.line(x_pos, baseline - 1, x_pos + w, baseline - 1)
            if url:
                self.c.linkURL(url, (x_pos, baseline - 2, x_pos + w, baseline + SIZE_BODY), relative=0)
            return x_pos + w

        def draw_plain(x_pos: float, text: str) -> float:
            self.c.setFont(FONT, SIZE_BODY)
            self.c.setFillColor(black)
            self.c.drawString(x_pos, baseline, text)
            return x_pos + pdfmetrics.stringWidth(text, FONT, SIZE_BODY)

        github_url = contact.get("github_url") or ""
        x = draw_link_seg(x, email, f"mailto:{email}" if email else None)
        x = draw_pipe(x)
        x = draw_plain(x, mobile)
        x = draw_pipe(x)
        x = draw_link_seg(x, linkedin, contact.get("linkedin_url"))
        x = draw_pipe(x)
        x = draw_link_seg(x, portfolio, contact.get("portfolio_url"))
        x = draw_pipe(x)
        x = draw_link_seg(x, f"{github_label}: ", github_url or None)
        draw_link_seg(x, handle, github_url or None)
        self.c.setFillColor(black)

    def _wrap_rich_lines(
        self, runs: list[tuple[str, bool, str | None]], size: float, max_width: float
    ) -> list[list[tuple[str, bool, str | None]]]:
        """Word-wrap rich runs into lines of (text, bold, url) segments."""
        # Flatten to word-level tokens preserving bold/url and leading spaces via join
        tokens: list[tuple[str, bool, str | None]] = []
        for text, bold, url in runs:
            parts = re.split(r"(\s+)", text)
            for part in parts:
                if part:
                    tokens.append((part, bold, url))

        lines: list[list[tuple[str, bool, str | None]]] = []
        current: list[tuple[str, bool, str | None]] = []
        current_w = 0.0

        def flush() -> None:
            nonlocal current, current_w
            if current:
                # strip leading whitespace on a line
                while current and current[0][0].isspace():
                    current.pop(0)
                if current:
                    lines.append(current)
            current = []
            current_w = 0.0

        for text, bold, url in tokens:
            if text.isspace():
                # defer spaces until next non-space (avoid trailing)
                if not current:
                    continue
                space_w = _run_width(text, bold, size)
                if current_w + space_w > max_width:
                    flush()
                    continue
                current.append((text, bold, url))
                current_w += space_w
                continue

            w = _run_width(text, bold, size)
            # If word alone exceeds max, place it anyway on its own line
            if current and current_w + w > max_width:
                flush()
            current.append((text, bold, url))
            current_w += w
        flush()
        return lines or [[("", False, None)]]

    def _draw_rich_wrapped(self, x: float, top: float, text: str, size: float, max_x: float) -> float:
        runs = _parse_rich_runs(text)
        lines = self._wrap_rich_lines(runs, size, max_x - x)
        current_top = top
        line_height = size * 1.22
        for line_runs in lines:
            cx = x
            baseline = _y(current_top) - size
            span_url: str | None = None
            span_x = x

            def close_span(end_x: float, url: str | None, start_x: float) -> None:
                """Underline + one link rect per contiguous same-url span on this line."""
                if not url or end_x <= start_x:
                    return
                self.c.setStrokeColor(LINK_COLOR)
                self.c.setLineWidth(1.0)
                self.c.line(start_x, baseline - 1, end_x, baseline - 1)
                self.c.linkURL(url, (start_x, baseline - 2, end_x, baseline + size), relative=0)

            for seg, bold, url in line_runs:
                if url != span_url:
                    close_span(cx, span_url, span_x)
                    span_url, span_x = url, cx
                font = FONT_BOLD if bold else FONT
                self.c.setFont(font, size)
                self.c.setFillColor(LINK_COLOR if url else black)
                self.c.drawString(cx, baseline, seg)
                cx += pdfmetrics.stringWidth(seg, font, size)
            close_span(cx, span_url, span_x)
            current_top += line_height
        self.c.setFillColor(black)
        return current_top

    def _draw_bullet_text(self, top: float, text: str, size: float = 10.5) -> float:
        # Draw "●" as a filled disc: neither Helvetica/WinAnsi nor EBGaramond has U+25CF,
        # so the glyph would render as .notdef.
        self.c.setFillColor(black)
        self.c.circle(
            BULLET_X + BULLET_RADIUS,
            _y(top) - size + BULLET_RADIUS + size * 0.22,
            BULLET_RADIUS,
            stroke=0,
            fill=1,
        )
        return self._draw_rich_wrapped(BULLET_TEXT_X, top, text, size, PAGE_RIGHT)

    def _draw_project_header(self, proj: dict) -> None:
        title = proj.get("title", "")
        self._draw_text(LEFT, self.y, title, FONT_BOLD, SIZE_PROJECT, black)
        x = LEFT + pdfmetrics.stringWidth(title, FONT_BOLD, SIZE_PROJECT)

        sep = " | "
        links = [proj.get("link_text", "Github"), *proj.get("extra_links", [])]
        urls = proj.get("urls") or []
        for i, label in enumerate(links):
            # separator in bold body size (matches PDF)
            self._draw_text(x, self.y, sep, FONT_BOLD, SIZE_BODY, black)
            x += pdfmetrics.stringWidth(sep, FONT_BOLD, SIZE_BODY)
            x = self._draw_link(x, self.y, label, SIZE_BODY, FONT_BOLD, urls[i] if i < len(urls) else None)

        date = proj.get("date", "")
        if date:
            self._draw_right_text(self.y, date, FONT_BOLD, SIZE_BODY)
        self.y += LINE_HEIGHT

    def _draw_experience_section(self, title: str, items: list) -> None:
        self._draw_section_header(title)
        for exp in items:
            company = exp.get("company", "")
            self._draw_two_col(
                self.y,
                company,
                exp.get("location", ""),
                size=SIZE_BODY,
                left_color=HEADING_COLOR,
            )
            # Optional live links rendered inline after the company name (no extra height)
            sep = " | "
            x = LEFT + pdfmetrics.stringWidth(company, FONT_BOLD, SIZE_BODY)
            for link in exp.get("links") or []:
                self._draw_text(x, self.y, sep, FONT_BOLD, SIZE_BODY, HEADING_COLOR)
                x += pdfmetrics.stringWidth(sep, FONT_BOLD, SIZE_BODY)
                x = self._draw_link(x, self.y, link.get("label", ""), SIZE_BODY, FONT_BOLD, link.get("url"))
            self.y += LINE_HEIGHT
            self._draw_two_col(
                self.y,
                exp.get("role", ""),
                exp.get("date", ""),
                FONT,
                FONT,
                SIZE_BODY,
            )
            self.y += LINE_HEIGHT
            for bullet in exp.get("bullets", []):
                self.y = self._draw_bullet_text(self.y, bullet, size=SIZE_BODY) + 0.2
            self.y += SECTION_END_LARGE

    def _draw_education_section(self, title: str, items: list) -> None:
        self._draw_section_header(title)
        for edu in items:
            self._draw_two_col(
                self.y,
                edu.get("institution", ""),
                edu.get("location", ""),
                size=SIZE_BODY,
                left_color=HEADING_COLOR,
            )
            self.y += LINE_HEIGHT
            self._draw_two_col(
                self.y,
                edu.get("degree", ""),
                edu.get("date", ""),
                FONT,
                FONT,
                SIZE_BODY,
            )
            self.y += LINE_HEIGHT
            course_work = edu.get("course_work", "")
            if course_work:
                self._draw_text(LEFT, self.y, f"Course Work - {course_work}", FONT, SIZE_BODY)
                self.y += LINE_HEIGHT
            self.y += SECTION_END_LARGE

    def _draw_skills_section(self, title: str, items: list) -> None:
        self._draw_section_header(title)
        for row in items:
            if isinstance(row, (list, tuple)) and len(row) >= 2:
                label, value = row[0], row[1]
            else:
                label, value = str(row), ""
            self._draw_text(LEFT, self.y, label, FONT_BOLD, SIZE_BODY)
            lw = pdfmetrics.stringWidth(label, FONT_BOLD, SIZE_BODY)
            self._draw_text(LEFT + lw, self.y, value, FONT, SIZE_BODY)
            self.y += LINE_HEIGHT
        self.y += SECTION_END_SMALL

    def _draw_bullets_section(self, title: str, items: list) -> None:
        self._draw_section_header(title)
        for item in items:
            self.y = self._draw_bullet_text(self.y, str(item), size=SIZE_BODY) + 0.2
        self.y += SECTION_END_LARGE

    def _draw_projects_section(self, title: str, items: list) -> None:
        self._draw_section_header(title)
        for proj in items:
            self._draw_project_header(proj)
            for bullet in proj.get("bullets", []):
                self.y = self._draw_bullet_text(self.y, bullet, size=SIZE_BODY) + 0.2
            self.y += SECTION_END_LARGE

    def _draw_section(self, section: dict) -> None:
        title = section.get("title", "")
        items = section.get("items") or []
        sec_type = section.get("type", "bullets")
        if not items and sec_type != "skills":
            return
        if sec_type == "experience":
            self._draw_experience_section(title, items)
        elif sec_type == "education":
            self._draw_education_section(title, items)
        elif sec_type == "skills":
            self._draw_skills_section(title, items)
        elif sec_type == "projects":
            self._draw_projects_section(title, items)
        else:
            self._draw_bullets_section(title, items)

    def build(self) -> None:
        _register_fonts()
        data = self.content

        # === Name (16pt bold, centered) ===
        self.y = 32.4
        self._draw_centered_text(self.y, data.get("name", "RESUME"), FONT_BOLD, SIZE_NAME, HEADING_COLOR)
        self.y += SIZE_NAME + 2.0

        # === Contact ===
        contact = data.get("contact", {})
        self._draw_contact_line(self.y, contact)
        self.y += SIZE_BODY + SECTION_END_LARGE

        for section in data.get("sections") or []:
            self._draw_section(section)

        # Overflow guard: content must fit on one letter page
        if self.y > H - BOTTOM_MARGIN:
            raise ResumeOverflowError(
                f"Resume content overflows a single page "
                f"(cursor y={self.y:.1f}, limit={H - BOTTOM_MARGIN:.1f}). "
                "Shorten bullets or reduce section content."
            )
        page_num = self.c.getPageNumber()
        if page_num > 1:
            raise ResumeOverflowError(f"Resume spanned {page_num} pages; must be exactly 1.")

        self.c.save()
        logger.info("Resume PDF built: %s", self.filename)


def load_resume_content(path: Path | None = None) -> dict[str, Any]:
    """Load resume JSON from input/input_resume.json (required)."""
    json_path = path or (_ROOT / "input" / "input_resume.json")
    if not json_path.exists():
        raise FileNotFoundError(
            f"Resume JSON not found: {json_path}. Run `make json` to generate it from input/resume.pdf."
        )
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    logger.info("Loaded resume content from %s", json_path)
    return data


def build_resume_pdf(output_path: str | Path, content: dict[str, Any] | None = None) -> None:
    """Build resume PDF from content dict (defaults to loading input_resume.json)."""
    data = content if content is not None else load_resume_content()
    builder = ResumeBuilder(str(output_path), data)
    builder.build()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    output_path = Path(__file__).resolve().parent / "output_resume.pdf"
    try:
        build_resume_pdf(output_path, load_resume_content())
    except (ResumeOverflowError, FileNotFoundError, json.JSONDecodeError) as e:
        logger.error("%s", e)
        sys.exit(1)
    print(f"Resume PDF generated: {output_path}")
