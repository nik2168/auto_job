"""Node: refine only experience and projects for the job; rest of resume content stays the same."""

import copy
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from src.lib.config import get_llm, settings
from src.states import WorkflowState

logger = logging.getLogger(__name__)

_LENGTH_RULES = (
    "LENGTH RULES (critical — the output is rendered in a fixed-width PDF):\n"
    "- Each bullet is tagged with its maximum line count and character limit.\n"
    "- A [1-line max] bullet MUST be {max1} characters or fewer.\n"
    "- A [2-line max] bullet MUST be between {min2} and {max2} characters.\n"
    "- Count all characters including spaces and punctuation.\n"
    "- If your rewrite is too long, shorten it. If too short for a 2-line bullet, expand slightly.\n"
)


def _annotate_bullets(bullets: list[str]) -> str:
    """Tag each bullet with its line-count class and char limit."""
    max1 = settings.max_bullet_1line
    max2 = settings.max_bullet_2line
    lines_out = []
    for i, b in enumerate(bullets, 1):
        if len(b) <= max1:
            tag = f"[1-line max, keep under {max1} chars]"
        else:
            tag = f"[2-line max, keep between {max1 + 5}-{max2} chars]"
        lines_out.append(f"Bullet {i} {tag}: {b}")
    return "\n".join(lines_out)


def _refine_experience_and_projects(
    job_description: str,
    content: dict,
) -> dict:
    """Refine only experience and projects sections; return new content dict (rest copied)."""
    content = copy.deepcopy(content)
    llm = get_llm()
    max1 = settings.max_bullet_1line
    max2 = settings.max_bullet_2line
    length_rules = _LENGTH_RULES.format(max1=max1, min2=max1 + 5, max2=max2)

    # Refine experience
    experience = content.get("experience", [])
    if experience:
        logger.info("Refining %d experience entries", len(experience))
    for exp in experience:
        bullets = exp.get("bullets", [])
        if not bullets:
            continue
        system = (
            "You are a resume writer. Given a job description and a list of bullet points for one job, "
            "rewrite ONLY the bullets to be more relevant to the job. Keep the same count and order. "
            "Do not invent facts; only rephrase and emphasize relevant skills.\n\n"
            + length_rules + "\n"
            "Output one bullet per line, no numbering, no tags, no quotes."
        )
        user = (
            f"Job description:\n{job_description[:3500]}\n\n"
            f"Role: {exp.get('role', '')} at {exp.get('company', '')}\n\n"
            f"Current bullets (with length constraints):\n{_annotate_bullets(bullets)}\n\n"
            "Refined bullets (one per line, no numbering, no tags):"
        )
        try:
            response = llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
            text = (response.content if hasattr(response, "content") else str(response)).strip()
            refined_bullets = [ln.strip() for ln in text.split("\n") if ln.strip()]
            if len(refined_bullets) == len(bullets):
                for j, (orig, refined) in enumerate(zip(bullets, refined_bullets)):
                    max_chars = max1 if len(orig) <= max1 else max2
                    if len(refined) > max_chars:
                        logger.warning(
                            "Bullet %d exceeds %d-char limit (%d chars): %.50s...",
                            j + 1, max_chars, len(refined), refined
                        )
                exp["bullets"] = refined_bullets
            else:
                logger.warning("Experience bullet count mismatch, keeping original")
        except Exception as e:
            logger.warning("Experience refinement failed: %s", e)

    # Refine projects
    projects = content.get("projects", [])
    if projects:
        logger.info("Refining %d project entries", len(projects))
    for proj in projects:
        bullets = proj.get("bullets", [])
        if not bullets:
            continue
        system = (
            "You are a resume writer. Given a job description and a list of bullet points for one project, "
            "rewrite ONLY the bullets to be more relevant to the job. Keep the same count and order. "
            "Do not invent facts.\n\n"
            + length_rules + "\n"
            "Output one bullet per line, no numbering, no tags, no quotes."
        )
        user = (
            f"Job description:\n{job_description[:3500]}\n\n"
            f"Project: {proj.get('title', '')}\n\n"
            f"Current bullets (with length constraints):\n{_annotate_bullets(bullets)}\n\n"
            "Refined bullets (one per line, no numbering, no tags):"
        )
        try:
            response = llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
            text = (response.content if hasattr(response, "content") else str(response)).strip()
            refined_bullets = [ln.strip() for ln in text.split("\n") if ln.strip()]
            if len(refined_bullets) == len(bullets):
                for j, (orig, refined) in enumerate(zip(bullets, refined_bullets)):
                    max_chars = max1 if len(orig) <= max1 else max2
                    if len(refined) > max_chars:
                        logger.warning(
                            "Bullet %d exceeds %d-char limit (%d chars): %.50s...",
                            j + 1, max_chars, len(refined), refined
                        )
                proj["bullets"] = refined_bullets
            else:
                logger.warning("Project bullet count mismatch, keeping original")
        except Exception as e:
            logger.warning("Project refinement failed: %s", e)

    return content


def refine_resume(state: WorkflowState) -> dict:
    """Refine only experience and projects; name, contact, education, skills stay the same."""
    logger.info("Node: refine_resume — refining experience and projects only")
    job_description = state.get("job_description") or ""
    content = state.get("resume_content")
    if not content:
        return {"errors": (state.get("errors") or []) + ["No resume_content in state"]}

    refined_content = _refine_experience_and_projects(job_description, content)
    return {"refined_resume_content": refined_content}
