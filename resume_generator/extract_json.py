"""
Extract structured resume JSON from input/resume.pdf.

Usage:
    python -m resume_generator.extract_json
    make json
"""

from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path

import fitz

logger = logging.getLogger(__name__)

_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PDF = _ROOT / "input" / "resume.pdf"
DEFAULT_JSON = _ROOT / "input" / "input_resume.json"

_ZW = "\u200b"
_BULLET_RE = re.compile(r"^[●•]\s*")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
_PHONE_RE = re.compile(r"\+?\d[\d\s-]{8,}\d")
_SECTION_RE = re.compile(r"^[A-Z][A-Z0-9\s&/'-]{1,40}$")
_Y_TOL = 3.0
_RIGHT_COL_X = 350.0


def _is_bold(span: dict) -> bool:
    flags = span.get("flags", 0)
    font = span.get("font", "")
    return bool(flags & 2**4) or "bold" in font.lower()


def _clean(text: str) -> str:
    return re.sub(r" {2,}", " ", text.replace(_ZW, "").replace("\xa0", " ")).strip()


def _rich_from_spans(spans: list[dict]) -> str:
    """Join spans with **bold** markers; merge adjacent same-weight runs."""
    runs: list[tuple[str, bool]] = []
    for s in spans:
        t = s["text"].replace(_ZW, "")
        if not t:
            continue
        bold = s["bold"]
        if runs and runs[-1][1] == bold:
            runs[-1] = (runs[-1][0] + t, bold)
        else:
            runs.append((t, bold))
    parts: list[str] = []
    for text, bold in runs:
        text = text.strip("\n")
        if not text.strip():
            parts.append(text)
            continue
        if bold:
            # Don't bold pure whitespace / punctuation-only separators of length 1 spaces
            stripped = text.strip()
            if stripped:
                lead = text[: len(text) - len(text.lstrip())]
                trail = text[len(text.rstrip()) :]
                parts.append(f"{lead}**{stripped}**{trail}")
            else:
                parts.append(text)
        else:
            parts.append(text)
    return "".join(parts).strip()


def _extract_lines(page: fitz.Page) -> list[dict]:
    """Collect text lines merged by similar y (handles two-column rows)."""
    raw: list[dict] = []
    data = page.get_text("dict")
    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            spans_out = []
            for s in line.get("spans", []):
                text = s.get("text", "")
                if not text:
                    continue
                spans_out.append(
                    {
                        "text": text,
                        "bold": _is_bold(s),
                        "x": float(s["bbox"][0]),
                        "size": float(s.get("size", 0)),
                    }
                )
            if not spans_out:
                continue
            y = float(line["bbox"][1])
            raw.append({"y": y, "spans": spans_out})

    raw.sort(key=lambda r: (r["y"], r["spans"][0]["x"]))
    merged: list[dict] = []
    for row in raw:
        if merged and abs(merged[-1]["y"] - row["y"]) <= _Y_TOL:
            merged[-1]["spans"].extend(row["spans"])
            merged[-1]["spans"].sort(key=lambda s: s["x"])
        else:
            merged.append({"y": row["y"], "spans": list(row["spans"])})

    lines: list[dict] = []
    for row in merged:
        spans = row["spans"]
        plain = _clean("".join(s["text"] for s in spans))
        if not plain:
            continue
        left_spans = [s for s in spans if s["x"] < _RIGHT_COL_X]
        right_spans = [s for s in spans if s["x"] >= _RIGHT_COL_X]
        left = _clean("".join(s["text"] for s in left_spans)) if left_spans else plain
        right = _clean("".join(s["text"] for s in right_spans)) if right_spans else ""
        lines.append(
            {
                "y": row["y"],
                "text": plain,
                "rich": _rich_from_spans(spans),
                "left": left,
                "right": right,
                "spans": spans,
            }
        )
    return lines


def _classify_section(title: str) -> str:
    t = title.upper()
    if "EXPERIENCE" in t or "EMPLOYMENT" in t or "WORK HISTORY" in t:
        return "experience"
    if "EDUCATION" in t:
        return "education"
    if "SKILL" in t:
        return "skills"
    if "PROJECT" in t:
        return "projects"
    return "bullets"


def _is_section_header(line: dict) -> bool:
    text = _clean(line["text"]).replace(_ZW, "")
    if not text or _BULLET_RE.match(text):
        return False
    # Strip soft hyphens / odd chars
    core = re.sub(r"[^\w\s&/'-]", "", text).strip()
    if len(core) < 3 or len(core) > 40:
        return False
    if not _SECTION_RE.match(core):
        return False
    # Prefer bold / larger headers
    sizes = [s["size"] for s in line["spans"] if _clean(s["text"])]
    avg = sum(sizes) / len(sizes) if sizes else 0
    return avg >= 10.5 or any(s["bold"] for s in line["spans"] if _clean(s["text"]))


def _parse_contact(line_text: str, links: list[dict]) -> dict:
    text = _clean(line_text)
    parts = [p.strip() for p in text.split("|")]
    contact: dict = {
        "email": "",
        "mobile": "",
        "linkedin_label": "Linkedin",
        "portfolio_label": "Portfolio",
        "github_handle": "",
    }
    email_m = _EMAIL_RE.search(text)
    if email_m:
        contact["email"] = email_m.group(0)
    phone_m = _PHONE_RE.search(text)
    if phone_m:
        contact["mobile"] = re.sub(r"\s+", " ", phone_m.group(0)).strip()

    for p in parts:
        pl = p.lower()
        if "linkedin" in pl:
            contact["linkedin_label"] = p.strip()
        elif "portfolio" in pl:
            contact["portfolio_label"] = p.strip()
        elif "github" in pl:
            # "GitHub: handle" or "Github: handle"
            if ":" in p:
                label, handle = p.split(":", 1)
                contact["github_handle"] = handle.strip()
            else:
                contact["github_handle"] = ""

    for link in links:
        uri = link.get("uri") or ""
        if uri.startswith("mailto:"):
            contact["email"] = uri[7:] or contact["email"]
        elif "linkedin.com" in uri:
            contact["linkedin_url"] = uri.rstrip("/")
        elif "github.com" in uri and "/nik" in uri and uri.count("/") <= 3:
            contact["github_url"] = uri.rstrip("/")
            if not contact["github_handle"]:
                contact["github_handle"] = uri.rstrip("/").split("/")[-1]
        elif uri.startswith("http") and "github.com" not in uri and "linkedin.com" not in uri and "youtu" not in uri:
            # likely portfolio
            if "portfolio_url" not in contact:
                contact["portfolio_url"] = uri
    return contact


def _strip_bullet(text: str) -> str:
    return _BULLET_RE.sub("", text).strip()


def _parse_experience(body: list[dict]) -> list[dict]:
    items: list[dict] = []
    i = 0
    while i < len(body):
        line = body[i]
        text = line["text"]
        if _BULLET_RE.match(text):
            # orphan bullet — attach to last job if any
            if items:
                items[-1]["bullets"].append(_strip_bullet(line["rich"]))
            i += 1
            continue
        # company / location
        company = line["left"] or text
        location = line["right"]
        i += 1
        role, date = "", ""
        if i < len(body) and not _BULLET_RE.match(body[i]["text"]) and not _is_section_header(body[i]):
            role = body[i]["left"] or body[i]["text"]
            date = body[i]["right"]
            i += 1
        bullets: list[str] = []
        while i < len(body):
            t = body[i]["text"]
            if _BULLET_RE.match(t):
                bullets.append(_strip_bullet(body[i]["rich"]))
                i += 1
                # wrap continuations
                while i < len(body):
                    nt = body[i]["text"]
                    if _BULLET_RE.match(nt) or _is_section_header(body[i]):
                        break
                    # next job: has right column location-like OR bold company without bullet
                    if body[i]["right"] and not _BULLET_RE.match(nt):
                        # could be continuation if left is lowercase start
                        left = body[i]["left"]
                        if left and left[0].islower():
                            bullets[-1] = bullets[-1] + " " + _clean(body[i]["rich"])
                            i += 1
                            continue
                        break
                    if body[i]["left"] and not body[i]["right"]:
                        # continuation line
                        bullets[-1] = bullets[-1] + " " + _clean(body[i]["rich"] or body[i]["text"])
                        i += 1
                        continue
                    break
                continue
            break
        items.append(
            {
                "company": company,
                "location": location,
                "role": role,
                "date": date,
                "bullets": bullets,
            }
        )
    return items


def _parse_education(body: list[dict]) -> list[dict]:
    if not body:
        return []
    institution = body[0]["left"] or body[0]["text"]
    location = body[0]["right"]
    degree, date, course_work = "", "", ""
    if len(body) > 1:
        degree = body[1]["left"] or body[1]["text"]
        date = body[1]["right"]
    for line in body[2:]:
        t = line["text"]
        if t.lower().startswith("course work"):
            course_work = re.sub(r"(?i)^course work\s*-\s*", "", t).strip()
        elif not degree:
            degree = t
    return [
        {
            "institution": institution,
            "location": location,
            "degree": degree,
            "date": date,
            "course_work": course_work,
        }
    ]


def _parse_skills(body: list[dict]) -> list[list[str]]:
    items: list[list[str]] = []
    for line in body:
        text = line["text"]
        if ":" in text:
            label, value = text.split(":", 1)
            items.append([f"{label.strip()}:", f" {value.strip()}"])
        elif text:
            items.append([text, ""])
    return items


def _parse_bullets(body: list[dict]) -> list[str]:
    items: list[str] = []
    for line in body:
        t = line["text"]
        if _BULLET_RE.match(t):
            items.append(_strip_bullet(line["rich"]))
        elif items and t and not _is_section_header(line):
            items[-1] = items[-1] + " " + _clean(line["rich"] or t)
        elif t:
            items.append(line["rich"] or t)
    return items


def _parse_projects(body: list[dict], page_links: list[dict]) -> list[dict]:
    items: list[dict] = []
    i = 0
    while i < len(body):
        line = body[i]
        if _BULLET_RE.match(line["text"]):
            if items:
                items[-1]["bullets"].append(_strip_bullet(line["rich"]))
            i += 1
            while i < len(body) and not _BULLET_RE.match(body[i]["text"]) and "|" not in body[i]["text"]:
                # continuation
                if _is_section_header(body[i]):
                    break
                # new project title usually has |
                items[-1]["bullets"][-1] += " " + _clean(body[i]["rich"] or body[i]["text"])
                i += 1
            continue
        # title | links
        raw = line["text"]
        parts = [p.strip() for p in raw.split("|")]
        title = parts[0].strip() if parts else raw
        link_labels = [p for p in parts[1:] if p]
        link_text = link_labels[0] if link_labels else "Github"
        extra = link_labels[1:]
        # map URLs near this line's y
        y = line["y"]
        urls = []
        for link in page_links:
            rect = link.get("from")
            if rect is None:
                continue
            mid_y = (rect.y0 + rect.y1) / 2
            if abs(mid_y - y) <= 8 and link.get("uri", "").startswith("http"):
                urls.append(link["uri"])
        i += 1
        bullets: list[str] = []
        while i < len(body):
            t = body[i]["text"]
            if "|" in t and not _BULLET_RE.match(t):
                break
            if _BULLET_RE.match(t):
                bullets.append(_strip_bullet(body[i]["rich"]))
                i += 1
                while i < len(body):
                    nt = body[i]["text"]
                    if _BULLET_RE.match(nt) or ("|" in nt and not _BULLET_RE.match(nt)) or _is_section_header(body[i]):
                        break
                    bullets[-1] += " " + _clean(body[i]["rich"] or nt)
                    i += 1
                continue
            break
        item = {
            "title": title,
            "link_text": link_text,
            "extra_links": extra,
            "date": "",
            "bullets": bullets,
        }
        if urls:
            item["urls"] = urls
        items.append(item)
    return items


def _parse_section_body(sec_type: str, body: list[dict], page_links: list[dict]) -> list:
    if sec_type == "experience":
        return _parse_experience(body)
    if sec_type == "education":
        return _parse_education(body)
    if sec_type == "skills":
        return _parse_skills(body)
    if sec_type == "projects":
        return _parse_projects(body, page_links)
    return _parse_bullets(body)


def extract_resume_dict(pdf_path: Path) -> dict:
    if not pdf_path.exists():
        raise FileNotFoundError(f"Resume PDF not found: {pdf_path}")

    doc = fitz.open(pdf_path)
    try:
        page = doc[0]
        lines = _extract_lines(page)
        links = page.get_links()
    finally:
        doc.close()

    if len(lines) < 2:
        raise ValueError(f"Could not extract enough text from {pdf_path}")

    name = _clean(lines[0]["text"])
    contact = _parse_contact(lines[1]["text"], links)

    # Split into sections
    sections_raw: list[tuple[str, list[dict]]] = []
    current_title: str | None = None
    current_body: list[dict] = []
    for line in lines[2:]:
        if _is_section_header(line):
            if current_title is not None:
                sections_raw.append((current_title, current_body))
            current_title = _clean(line["text"])
            current_body = []
        else:
            if current_title is None:
                continue
            current_body.append(line)
    if current_title is not None:
        sections_raw.append((current_title, current_body))

    sections = []
    for title, body in sections_raw:
        sec_type = _classify_section(title)
        items = _parse_section_body(sec_type, body, links)
        sections.append({"type": sec_type, "title": title, "items": items})

    return {"name": name, "contact": contact, "sections": sections}


def write_resume_json(pdf_path: Path | None = None, json_path: Path | None = None) -> Path:
    pdf = pdf_path or DEFAULT_PDF
    out = json_path or DEFAULT_JSON
    data = extract_resume_dict(pdf)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    logger.info("Wrote %s from %s (%d sections)", out, pdf, len(data.get("sections", [])))
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    try:
        path = write_resume_json()
    except Exception as e:
        logger.error("%s", e)
        sys.exit(1)
    print(f"Resume JSON written: {path}")
