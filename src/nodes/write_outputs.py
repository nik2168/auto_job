"""Node: write email.json, output_resume.pdf, and compare.json."""

import json
import logging
from pathlib import Path

from src.lib.config import settings
from src.utils.resume_builder import build_resume_pdf
from src.utils.resume_data import build_compare_content
from src.states import EmailContent, WorkflowState

logger = logging.getLogger(__name__)


def _write_email_json(path: Path, content: EmailContent) -> None:
    """Write email content as JSON to path."""
    path.write_text(json.dumps(content, indent=2), encoding="utf-8")
    logger.info("Wrote %s", path)


def write_outputs(state: WorkflowState) -> dict:
    """Write email.json, output_resume.pdf, and compare.json."""
    logger.info("Node: write_outputs — writing email.json, output_resume.pdf, compare.json")
    output_dir = Path(state.get("output_dir") or str(settings.output_dir))
    output_dir.mkdir(parents=True, exist_ok=True)

    email_path = output_dir / "email.json"
    output_resume_path = output_dir / "output_resume.pdf"
    compare_path = output_dir / "compare.json"

    email_content = state.get("email_content")
    if email_content:
        _write_email_json(email_path, email_content)

    refined_content = state.get("refined_resume_content")
    resume_content = state.get("resume_content")
    content_for_output = refined_content or resume_content

    if content_for_output:
        build_resume_pdf(output_resume_path, content_for_output)
    else:
        logger.warning("No resume_content in state; skipping output_resume.pdf")

    if resume_content and refined_content:
        compare_data = build_compare_content(resume_content, refined_content)
        compare_path.write_text(json.dumps(compare_data, indent=2), encoding="utf-8")
        logger.info("Wrote %s", compare_path)

    return {
        "output_email_path": str(email_path),
        "output_resume_path": str(output_resume_path),
        "output_compare_path": str(compare_path),
    }
