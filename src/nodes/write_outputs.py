"""Node: write email.json to output directory (plus tailored resume PDF in dynamic mode)."""

import json
import logging
import re
from pathlib import Path

from src.lib.config import settings
from src.states import EmailContent, WorkflowState

logger = logging.getLogger(__name__)


def _write_email_json(path: Path, content: EmailContent) -> None:
    """Write email content as JSON to path."""
    path.write_text(json.dumps(content, indent=2), encoding="utf-8")
    logger.info("Wrote %s", path)


def _write_email_txt(path: Path, content: EmailContent) -> None:
    """Write a human-readable email text file with real newlines."""
    subject = content.get("subject", "")
    to_placeholder = content.get("to_placeholder", "Hiring Manager")
    body = content.get("body", "")

    formatted = (
        f"To: {to_placeholder}\n"
        f"Subject: {subject}\n"
        "\n"
        f"{body}\n"
    )
    path.write_text(formatted, encoding="utf-8")
    logger.info("Wrote %s", path)


def _tailored_pdf_name(name: str) -> str:
    """Recruiter-visible attachment filename, e.g. 'Nikhil_Koshal_Resume.pdf'."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", name.strip()).strip("_")
    return f"{slug.title()}_Resume.pdf" if slug else "Resume.pdf"


def _build_tailored_pdf(output_dir: Path, content: dict) -> str | None:
    """Write tailored_resume.json and build the per-JD resume PDF; None on any failure."""
    # Lazy import: only dynamic-resume runs need reportlab / the resume_generator package.
    from resume_generator.generator import ResumeOverflowError, build_resume_pdf

    json_path = output_dir / "tailored_resume.json"
    json_path.write_text(json.dumps(content, indent=2), encoding="utf-8")
    logger.info("Wrote %s", json_path)

    pdf_path = output_dir / _tailored_pdf_name(content.get("name", ""))
    try:
        build_resume_pdf(pdf_path, content)
    except ResumeOverflowError as e:
        logger.warning("Tailored resume overflows one page (%s); falling back to static resume PDF", e)
        return None
    except Exception as e:
        logger.warning("Tailored resume PDF build failed: %s; falling back to static resume PDF", e)
        return None
    logger.info("Built tailored resume PDF: %s", pdf_path)
    return str(pdf_path)


def write_outputs(state: WorkflowState) -> dict:
    """Write email outputs (email.json and a formatted email.txt) to the output directory."""
    logger.info("Node: write_outputs — writing email.json and email.txt")
    output_dir = Path(state.get("output_dir") or str(settings.output_dir))
    output_dir.mkdir(parents=True, exist_ok=True)

    email_path = output_dir / "email.json"
    email_txt_path = output_dir / "email.txt"

    email_content = state.get("email_content")
    if email_content:
        _write_email_json(email_path, email_content)
        _write_email_txt(email_txt_path, email_content)

    result = {"output_email_path": str(email_path)}

    resume_content = state.get("resume_content")
    if state.get("dynamic_resume") and resume_content:
        pdf_path = _build_tailored_pdf(output_dir, resume_content)
        if pdf_path:
            result["tailored_resume_pdf_path"] = pdf_path

    return result
