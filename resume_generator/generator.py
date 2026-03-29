"""
Standalone resume PDF generator.
Uses Garamond (regular 10.5pt body, bold 11pt section headers, bold 16pt name) when available.
Fonts: project fonts/ (or FONTS_DIR), then Liberation Serif, then Helvetica fallback.

Layout order: Name -> Contact -> Summary -> Education -> Skills -> Work Experience -> Achievements -> Projects
Uses a running Y cursor instead of hardcoded positions.

Usage:
    python resume_generator/generator.py
    python -m resume_generator.generator
"""

import logging
import os
from pathlib import Path

from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from resume_generator.resume_content import DEFAULT_RESUME_CONTENT, ResumeContent

logger = logging.getLogger(__name__)

W, H = letter
# Horizontal: left margin, right edge, bullet column
LEFT = 43.2
RIGHT = 569.0
PAGE_RIGHT = 570.9
BULLET_X = 43.9
BULLET_TEXT_X = 57.4
# Font sizes (original spec)
SIZE_NAME = 16
SIZE_HEADER = 11
SIZE_BODY = 10.5
LINE_HEIGHT = SIZE_BODY * 1.22
# Space between end of section content and next section heading
SECTION_END_SMALL = 4.0 * 3   # 12.0
SECTION_END_LARGE = 6.0 * 1.5   # 9.0
# Space within section header (heading to line, line to content)
SECTION_HEADER_TO_LINE = 2.5
SECTION_LINE_TO_CONTENT = 8.0
LINK_COLOR = HexColor("#1155CC")
HEADING_COLOR = HexColor("#404040")

# Font names: set by _register_fonts() to Garamond* (TTF) or Helvetica (built-in)
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_ITALIC = "Helvetica-Oblique"

_ROOT = Path(__file__).resolve().parent.parent
_DEFAULT_FONTS_DIR = _ROOT / "src" / "lib"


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


class ResumeBuilder:
    def __init__(self, filename: str, content: ResumeContent | None = None):
        self.filename = filename
        self.c = canvas.Canvas(filename, pagesize=letter)
        self.c.setTitle("Resume")
        self.content: ResumeContent = content or DEFAULT_RESUME_CONTENT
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

    def _draw_bullet_text(self, top: float, text: str, font: str | None = None, size: float = 10.5) -> float:
        font = font or FONT
        bullet_size = size * 0.5
        self.c.setFont("Helvetica", bullet_size)
        self.c.setFillColor(black)
        self.c.drawString(BULLET_X, _y(top) - size + (size - bullet_size) / 4, "●")
        return self._draw_wrapped(BULLET_TEXT_X, top, text, font, size, PAGE_RIGHT)

    def _draw_wrapped(self, x: float, top: float, text: str, font: str, size: float, max_x: float) -> float:
        self.c.setFont(font, size)
        self.c.setFillColor(black)
        words = text.split(" ")
        line = ""
        current_top = top
        line_height = size * 1.22
        for word in words:
            test_line = f"{line} {word}".strip() if line else word
            w = pdfmetrics.stringWidth(test_line, font, size)
            if w > (max_x - x) and line:
                self.c.drawString(x, _y(current_top) - size, line)
                current_top += line_height
                line = word
            else:
                line = test_line
        if line:
            self.c.drawString(x, _y(current_top) - size, line)
            current_top += line_height
        return current_top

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
        self._draw_text(LEFT, top, left_text, left_font or FONT_BOLD, size, left_color)
        self._draw_right_text(top, right_text, right_font or FONT_BOLD, size, right_color)

    def _draw_link(self, x: float, top: float, text: str, size: float = 10.5) -> float:
        self.c.setFont(FONT, size)
        self.c.setFillColor(LINK_COLOR)
        self.c.drawString(x, _y(top) - size, text)
        w = pdfmetrics.stringWidth(text, FONT, size)
        self.c.setStrokeColor(LINK_COLOR)
        self.c.setLineWidth(1.0)
        self.c.line(x, _y(top) - size - 1, x + w, _y(top) - size - 1)
        self.c.setFillColor(black)
        return x + w

    def _draw_section_header(self, title: str) -> None:
        """Draw a section header with underline and advance self.y."""
        self._draw_text(LEFT, self.y, title, FONT_BOLD, SIZE_HEADER, HEADING_COLOR)
        self.y += SIZE_HEADER + SECTION_HEADER_TO_LINE
        self._draw_line(self.y)
        self.y += SECTION_LINE_TO_CONTENT

    def build(self) -> None:
        _register_fonts()
        data = self.content

        # === Name (16pt bold, centered) ===
        self.y = 32.4
        self._draw_centered_text(self.y, data.get("name", "RESUME"), FONT_BOLD, SIZE_NAME, HEADING_COLOR)
        self.y += SIZE_NAME + 2.0

        # === Contact (single centered line): email | phone | Linkedin | Portfolio | Github: handle ===
        contact = data.get("contact", {})
        contact_line = (
            f"{contact.get('email', '')} | {contact.get('mobile', '')} | "
            f"{contact.get('linkedin_label', 'Linkedin')} | "
            f"{contact.get('portfolio_label', 'Portfolio')} | "
            f"Github: {contact.get('github_handle', '')}"
        )
        self._draw_centered_text(self.y, contact_line, FONT, SIZE_BODY, LINK_COLOR)
        self.y += SIZE_BODY + SECTION_END_LARGE

        # === Summary ===
        self._draw_section_header("SUMMARY")
        summary = data.get("summary", "")
        if summary:
            self.y = self._draw_wrapped(LEFT, self.y, summary, FONT, SIZE_BODY, PAGE_RIGHT)
            self.y += SECTION_END_SMALL

        # === Education ===
        self._draw_section_header("EDUCATION")
        edu = data.get("education", {})
        self._draw_two_col(self.y, edu.get("institution", ""), edu.get("location", ""), size=SIZE_BODY, left_color=HEADING_COLOR)
        self.y += LINE_HEIGHT
        self._draw_two_col(
            self.y,
            edu.get("degree", ""),
            edu.get("date", ""),
            FONT,
            FONT,
            SIZE_BODY,
            left_color=HEADING_COLOR,
        )
        self.y += LINE_HEIGHT + SECTION_END_LARGE

        # === Skills ===
        self._draw_section_header("SKILLS")
        for label, value in data.get("skills", []):
            self._draw_text(LEFT, self.y, label, FONT_BOLD, SIZE_BODY)
            lw = pdfmetrics.stringWidth(label, FONT_BOLD, SIZE_BODY)
            self._draw_text(LEFT + lw, self.y, value, FONT, SIZE_BODY)
            self.y += LINE_HEIGHT
        self.y += SECTION_END_SMALL

        # === Work Experience ===
        self._draw_section_header("WORK EXPERIENCE")
        for exp in data.get("experience", []):
            self._draw_two_col(self.y, exp.get("company", ""), exp.get("location", ""), size=SIZE_BODY, left_color=HEADING_COLOR)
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

        # === Achievements ===
        achievements = data.get("achievements") or []
        if achievements:
            self._draw_section_header("ACHIEVEMENTS")
            for achievement in achievements:
                self.y = self._draw_bullet_text(self.y, achievement, size=SIZE_BODY) + 0.2
            self.y += SECTION_END_LARGE

        # === Projects ===
        self._draw_section_header("PROJECTS")
        for proj in data.get("projects", []):
            proj_title = proj.get("title", "") + "  | "
            self._draw_text(LEFT, self.y, proj_title, FONT_BOLD, SIZE_BODY)
            pw = pdfmetrics.stringWidth(proj_title, FONT_BOLD, SIZE_BODY)
            self._draw_link(LEFT + pw, self.y, proj.get("link_text", "Github"), SIZE_BODY)
            date = proj.get("date", "")
            if date:
                self._draw_right_text(self.y, date, FONT_BOLD, SIZE_BODY)
            self.y += LINE_HEIGHT
            for bullet in proj.get("bullets", []):
                self.y = self._draw_bullet_text(self.y, bullet, size=SIZE_BODY) + 0.2
            self.y += SECTION_END_LARGE

        self.c.save()
        logger.info("Resume PDF built: %s", self.filename)


def build_resume_pdf(output_path: str | Path, content: ResumeContent | None = None) -> None:
    """Build resume PDF from content dict."""
    builder = ResumeBuilder(str(output_path), content)
    builder.build()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    output_path = Path(__file__).resolve().parent / "output_resume.pdf"
    build_resume_pdf(output_path)
    print(f"Resume PDF generated: {output_path}")
