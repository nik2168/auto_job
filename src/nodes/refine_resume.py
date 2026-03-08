"""Node: refine summary and experience role names for the job in a single LLM call."""

import copy
import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from src.lib.config import get_llm
from src.states import WorkflowState

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a resume strategist. Given a job description and the candidate's current resume content, \
produce a JSON object with exactly these keys:

1. "summary" — Rewrite the candidate's summary to highlight experience and strengths most relevant \
to this job. Keep it 2-3 sentences. Do not invent facts.

2. "roles" — For each work experience (in order), choose the most relevant job title from ONLY \
these three options: "AI Engineer", "Software Development Engineer", "Full Stack Developer". \
Then apply the correct seniority prefix based on the role's position:
  - Most recent role (MindCres Technologies): keep as-is, no prefix — use the base title only.
  - Second role: prefix with "Jr." (e.g. "Jr. AI Engineer").
  - Third/oldest role: append "Intern" (e.g. "Full Stack Developer Intern").
Pick the title that best matches the target job description for each role. Stay truthful.

Output ONLY valid JSON, no markdown fences, no extra text:
{"summary": "...", "roles": ["...", "...", "..."]}
"""


def _build_resume_context(content: dict) -> str:
    """Build a compact text representation of the resume for the LLM."""
    parts = []
    parts.append(f"Summary: {content.get('summary', '')}")
    parts.append("Achievements:")
    for a in content.get("achievements", []):
        parts.append(f"  - {a}")
    parts.append("Experience (in order):")
    for exp in content.get("experience", []):
        parts.append(f"  Role: {exp.get('role', '')} at {exp.get('company', '')}")
        for b in exp.get("bullets", []):
            parts.append(f"    - {b}")
    return "\n".join(parts)


def _refine_for_job(job_description: str, content: dict) -> dict:
    """Single LLM call to refine summary and role names."""
    content = copy.deepcopy(content)
    llm = get_llm()

    resume_context = _build_resume_context(content)
    user_msg = (
        f"Job description:\n{job_description[:3500]}\n\n"
        f"Current resume content:\n{resume_context}\n\n"
        f"Number of roles: {len(content.get('experience', []))}\n\n"
        "Produce the JSON now:"
    )

    try:
        response = llm.invoke([
            SystemMessage(content=_SYSTEM_PROMPT),
            HumanMessage(content=user_msg),
        ])
        text = (response.content if hasattr(response, "content") else str(response)).strip()
        # Strip markdown fences if present
        if "```" in text:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                text = text[start:end]
        result = json.loads(text)

        # Apply summary
        if "summary" in result and isinstance(result["summary"], str):
            content["summary"] = result["summary"]
            logger.info("Summary refined")

        # Apply role names
        roles = result.get("roles", [])
        experience = content.get("experience", [])
        if isinstance(roles, list) and len(roles) == len(experience):
            for i, role in enumerate(roles):
                if isinstance(role, str) and role.strip():
                    experience[i]["role"] = role.strip()
            logger.info("Role names refined (%d roles)", len(roles))
        else:
            logger.warning("Roles count mismatch, keeping original")

    except (json.JSONDecodeError, Exception) as e:
        logger.warning("Refinement failed, keeping original content: %s", e)

    return content


def refine_resume(state: WorkflowState) -> dict:
    """Refine summary and role names; achievements, bullets, projects, skills stay the same."""
    logger.info("Node: refine_resume — single LLM call for summary, roles")
    job_description = state.get("job_description") or ""
    content = state.get("resume_content")
    if not content:
        return {"errors": (state.get("errors") or []) + ["No resume_content in state"]}

    refined_content = _refine_for_job(job_description, content)
    return {"refined_resume_content": refined_content}
