"""Node: load stored resume content (from JSON or default). Only experience & projects will be refined."""

import json
import logging
from pathlib import Path

from src.lib.config import settings
from src.utils.resume_data import DEFAULT_RESUME_CONTENT
from src.states import WorkflowState

logger = logging.getLogger(__name__)


def load_resume_content(state: WorkflowState) -> dict:
    """Load resume content from input/input_resume.json or use default."""
    logger.info("Node: load_resume_content — loading stored resume content")
    content_path = settings.input_dir / settings.resume_content_filename

    if content_path.exists():
        try:
            content = json.loads(content_path.read_text(encoding="utf-8"))
            logger.info("Loaded resume content from %s", content_path)
        except Exception as e:
            logger.warning("Could not load %s, using default: %s", content_path, e)
            content = dict(DEFAULT_RESUME_CONTENT)
    else:
        content = dict(DEFAULT_RESUME_CONTENT)
        logger.info("Using default resume content (no %s)", content_path)

    return {"resume_content": content}
