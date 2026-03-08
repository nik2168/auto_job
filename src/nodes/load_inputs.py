"""Node: load job description and resolve paths."""

import logging
from pathlib import Path

from src.lib.config import settings
from src.states import WorkflowState

logger = logging.getLogger(__name__)


def load_inputs(state: WorkflowState) -> dict:
    """Load job description and output dir; return state updates or errors."""
    logger.info("Node: load_inputs — reading job description and paths")
    job_path = settings.input_dir / settings.job_description_filename

    if not job_path.exists():
        err = f"Missing: {job_path}"
        logger.error("%s", err)
        return {"errors": (state.get("errors") or []) + [err]}

    job_description = job_path.read_text(encoding="utf-8", errors="replace").strip()
    logger.info("Job description loaded, length=%d chars", len(job_description))

    return {
        "job_description": job_description,
        "output_dir": str(settings.output_dir),
    }
