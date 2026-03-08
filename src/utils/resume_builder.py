"""
Generate resume PDF from resume content (same layout as generate_resume.py).
Uses Garamond (regular 10.5pt body, bold 11pt section headers, bold 16pt name) when available.
Fonts: project fonts/ (or FONTS_DIR), then Liberation Serif, then Helvetica fallback.
"""

import logging
from pathlib import Path

from reportlab.lib.colors import HexColor, black
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from src.lib.config import settings
from src.utils.resume_data import DEFAULT_RESUME_CONTENT, ResumeContent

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
LINK_COLOR = HexColor("#1155CC")
HEADING_COLOR = HexColor("#404040")

# Font names: set by _register_fonts() to Garamond* (TTF) or Helvetica (built-in)
FONT = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_ITALIC = "Helvetica-Oblique"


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


def _register_fonts() -> None:
    """Register Garamond from fonts_dir, then Liberation Serif, else Helvetica."""
    global FONT, FONT_BOLD, FONT_ITALIC
    base = settings.fonts_dir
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

    def build(self) -> None:
        _register_fonts()
        c = self.c
        data = self.content

        # Name (16pt bold, Y=32.4)
        self._draw_centered_text(32.4, data.get("name", "RESUME"), FONT_BOLD, SIZE_NAME, HEADING_COLOR)

        # Contact line 1 (10.5pt, Y=50.6)
        contact = data.get("contact", {})
        t = 50.6
        self._draw_text(LEFT, t, "Github: ", FONT, SIZE_BODY)
        w1 = pdfmetrics.stringWidth("Github: ", FONT, SIZE_BODY)
        self._draw_link(LEFT + w1, t, contact.get("github_handle", ""), SIZE_BODY)
        email_label = "Email: "
        email_addr = contact.get("email", "")
        email_w = pdfmetrics.stringWidth(email_label + email_addr, FONT, SIZE_BODY)
        email_x = PAGE_RIGHT - email_w
        self._draw_text(email_x, t, email_label, FONT, SIZE_BODY)
        self._draw_link(email_x + pdfmetrics.stringWidth(email_label, FONT, SIZE_BODY), t, email_addr, SIZE_BODY)

        # Contact line 2 (10.5pt, Y=63.4)
        t = 63.4
        nx = self._draw_link(LEFT, t, contact.get("linkedin_label", "Linkedin"), SIZE_BODY)
        self._draw_text(nx + 2, t, " | ", FONT, SIZE_BODY)
        nx2 = nx + 2 + pdfmetrics.stringWidth(" | ", FONT, SIZE_BODY)
        self._draw_link(nx2, t, contact.get("portfolio_label", "Portfolio"), SIZE_BODY)
        self._draw_right_text(t, "Mobile: " + contact.get("mobile", ""), FONT, SIZE_BODY)

        # Education (header 11pt, line at 110.5; body 10.5pt)
        edu = data.get("education", {})
        self._draw_text(LEFT, 98.8, "EDUCATION", FONT_BOLD, SIZE_HEADER, HEADING_COLOR)
        self._draw_line(112.5)
        self._draw_two_col(120.4, edu.get("institution", ""), edu.get("location", ""), size=SIZE_BODY, left_color=HEADING_COLOR)
        self._draw_two_col(
            133.1,
            edu.get("degree", ""),
            edu.get("date", ""),
            FONT,
            FONT,
            SIZE_BODY,
            left_color=HEADING_COLOR,
        )
        t = 158.6
        self._draw_text(LEFT, t, "Courses:", FONT_BOLD, SIZE_BODY)
        lw = pdfmetrics.stringWidth("Courses: ", FONT_BOLD, SIZE_BODY)
        self._draw_wrapped(LEFT + lw, t, edu.get("courses", ""), FONT, SIZE_BODY, PAGE_RIGHT)

        # Skills (header 11pt, line at 221.5; rows 10.5pt)
        self._draw_text(LEFT, 209.8, "SKILLS SUMMARY", FONT_BOLD, SIZE_HEADER, HEADING_COLOR)
        self._draw_line(223.5)
        y_skills = [231.4, 244.1, 256.9, 269.6, 282.4, 295.1]
        for i, (label, value) in enumerate(data.get("skills", [])[:6]):
            st = y_skills[i] if i < len(y_skills) else y_skills[-1] + (i - 5) * 12.7
            self._draw_text(LEFT, st, label, FONT_BOLD, SIZE_BODY)
            lw = pdfmetrics.stringWidth(label, FONT_BOLD, SIZE_BODY)
            self._draw_text(LEFT + lw, st, value, FONT, SIZE_BODY)

        # Work experience (header 11pt, line at 345.5; body 10.5pt)
        self._draw_text(LEFT, 333.5, "WORK EXPERIENCE", FONT_BOLD, SIZE_HEADER, HEADING_COLOR)
        self._draw_line(347.5)
        y_base = 355.1
        for exp in data.get("experience", []):
            self._draw_two_col(y_base, exp.get("company", ""), exp.get("location", ""), size=SIZE_BODY, left_color=HEADING_COLOR)
            self._draw_two_col(
                y_base + 12.7,
                exp.get("role", ""),
                exp.get("date", ""),
                FONT,
                FONT,
                SIZE_BODY,
            )
            top = y_base + 25.5
            for bullet in exp.get("bullets", []):
                top = self._draw_bullet_text(top, bullet, size=SIZE_BODY) + 0.2
            y_base = top + 12.0

        # Projects (header 11pt, line at 584.5; body 10.5pt)
        self._draw_text(LEFT, 572.0, "PROJECTS", FONT_BOLD, SIZE_HEADER, HEADING_COLOR)
        self._draw_line(586.5)
        y_proj = 593.6
        for proj in data.get("projects", []):
            proj_title = proj.get("title", "") + "  | "
            self._draw_text(LEFT, y_proj, proj_title, FONT_BOLD, SIZE_BODY)
            pw = pdfmetrics.stringWidth(proj_title, FONT_BOLD, SIZE_BODY)
            self._draw_link(LEFT + pw, y_proj, proj.get("link_text", "Github"), SIZE_BODY)
            self._draw_right_text(y_proj, proj.get("date", ""), FONT_BOLD, SIZE_BODY)
            y_proj += 12.8
            for bullet in proj.get("bullets", []):
                y_proj = self._draw_bullet_text(y_proj, bullet, size=SIZE_BODY) + 0.2
            y_proj += 12.0

        c.save()
        logger.info("Resume PDF built: %s", self.filename)


def build_resume_pdf(output_path: str | Path, content: ResumeContent) -> None:
    """Build resume PDF from content dict."""
    builder = ResumeBuilder(str(output_path), content)
    builder.build()
