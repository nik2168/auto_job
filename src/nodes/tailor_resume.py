"""Node: tailor resume content to the job description via LLM (dynamic resume mode)."""

import copy
import json
import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage

from src.lib.config import get_llm, settings
from src.states import WorkflowState

logger = logging.getLogger(__name__)

# Skills rows render as a single unwrapped line in the PDF; keep label+value under this.
_MAX_SKILL_ROW_CHARS = 105
_URL_RE = re.compile(r"\]\(([^)]+)\)")


def _strip_json_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _find_section(content: dict, sec_type: str) -> dict | None:
    for section in content.get("sections") or []:
        if section.get("type") == sec_type:
            return section
    return None


def _tailor_patch_via_llm(job_description: str, content: dict) -> dict | None:
    """Ask the LLM for a constrained tailoring patch (never the full resume JSON)."""
    exp_section = _find_section(content, "experience") or {}
    skills_section = _find_section(content, "skills") or {}
    exp_items = exp_section.get("items") or []
    skill_rows = skills_section.get("items") or []
    top_bullets = (exp_items[0].get("bullets") or []) if exp_items else []

    roles_summary = [
        f"{i + 1}. {exp.get('role', '')} at {exp.get('company', '')} ({exp.get('date', '')})"
        for i, exp in enumerate(exp_items)
    ]
    max_bullet_len = max(settings.max_bullet_2line, max((len(b) for b in top_bullets), default=0))

    system_prompt = (
        "You tailor a candidate's resume to a specific job description to improve ATS keyword matching. "
        "You must NOT invent experience, employers, dates, metrics, or achievements. "
        "Return ONLY valid JSON with these keys:\n"
        "- target_job_title: the role title this JD is hiring for (e.g. 'React Native Developer').\n"
        "- experience_role_titles: array with one re-framed role title per work experience entry, in the "
        "same order as given. Re-frame each title toward the target role while staying truthful to the "
        "work described; keep the seniority level (an internship stays an Intern title, a contract role "
        "keeps Contract). Never change company names or dates.\n"
        "- skills: array of [label, value] rows in the same format as the input. Reorder rows so the most "
        "JD-relevant category comes first, and within each row put the most relevant items first. Remove "
        "items clearly irrelevant to this JD. You may add a skill the JD requires ONLY if it is closely "
        "adjacent to the candidate's existing skills (e.g. Express -> NestJS, React -> TypeScript); never "
        f"add unrelated tech the candidate has no basis for. Keep at most {len(skill_rows)} rows and keep "
        "each row's label+value under 100 characters.\n"
        "- top_experience_bullets: array of bullets for the FIRST (most recent) experience entry only. "
        "Reorder them so the most JD-relevant come first; you may lightly reword to naturally include JD "
        "keywords. Keep every [label](url) markdown link and **bold** marker exactly as written. Do not "
        f"invent numbers or facts. Keep at most {len(top_bullets)} bullets, each under "
        f"{max_bullet_len} characters."
    )

    user_prompt = (
        f"Job description:\n{job_description}\n\n"
        f"Work experience entries (order matters):\n" + "\n".join(roles_summary) + "\n\n"
        f"Current skills rows:\n{json.dumps(skill_rows, indent=2)}\n\n"
        f"Bullets of the first experience entry:\n{json.dumps(top_bullets, indent=2)}\n\n"
        "Output the tailoring patch as JSON "
        '{"target_job_title", "experience_role_titles", "skills", "top_experience_bullets"}.'
    )

    try:
        llm = get_llm()
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
        return json.loads(_strip_json_fences(response.content))
    except Exception as e:
        logger.warning("LLM resume tailoring failed: %s", e)
        return None


def _cap_skill_row(label: str, value: str) -> str:
    """Trim a skills value so label+value fits on one PDF line, cutting at the last comma."""
    if len(label) + len(value) <= _MAX_SKILL_ROW_CHARS:
        return value
    truncated = value[: _MAX_SKILL_ROW_CHARS - len(label)]
    comma = truncated.rfind(",")
    if comma > 0:
        truncated = truncated[:comma]
    return truncated.rstrip(", ")


def _apply_skills_patch(skills_section: dict, patch_rows: object) -> None:
    original = skills_section.get("items") or []
    if not isinstance(patch_rows, list) or not patch_rows:
        return
    rows: list[list[str]] = []
    for row in patch_rows[: len(original)]:
        if not (isinstance(row, (list, tuple)) and len(row) >= 2):
            logger.warning("Skipping malformed skills patch row: %s", row)
            return
        label, value = str(row[0]), str(row[1])
        if not label.strip():
            return
        # The PDF draws value immediately after the bold label; a leading space is the separator.
        value = f" {value.lstrip()}" if value.strip() else value
        rows.append([label, _cap_skill_row(label, value)])
    skills_section["items"] = rows


def _apply_role_titles_patch(exp_items: list, titles: object) -> None:
    if not isinstance(titles, list):
        return
    for i, title in enumerate(titles[: len(exp_items)]):
        if isinstance(title, str) and title.strip():
            exp_items[i]["role"] = title.strip()


def _apply_top_bullets_patch(exp_items: list, bullets: object) -> None:
    if not exp_items or not isinstance(bullets, list) or not bullets:
        return
    original = exp_items[0].get("bullets") or []
    if len(bullets) > len(original):
        logger.warning("Rejecting bullets patch: more bullets than original")
        return
    if not all(isinstance(b, str) and b.strip() for b in bullets):
        logger.warning("Rejecting bullets patch: non-string or empty bullet")
        return
    # Original bullets may already exceed the configured cap; never reject a reorder of them.
    max_len = max(settings.max_bullet_2line, max((len(b) for b in original), default=0))
    if any(len(b) > max_len for b in bullets):
        logger.warning("Rejecting bullets patch: bullet exceeds %d chars", max_len)
        return
    original_urls = {u for b in original for u in _URL_RE.findall(b)}
    patched_urls = {u for b in bullets for u in _URL_RE.findall(b)}
    if not original_urls.issubset(patched_urls):
        logger.warning("Rejecting bullets patch: markdown link(s) went missing")
        return
    exp_items[0]["bullets"] = list(bullets)


def _apply_patch(content: dict, patch: dict) -> dict:
    """Apply a validated tailoring patch to a deep copy; malformed fields keep the original."""
    tailored = copy.deepcopy(content)
    skills_section = _find_section(tailored, "skills")
    exp_section = _find_section(tailored, "experience")
    exp_items = (exp_section.get("items") or []) if exp_section else []

    if skills_section:
        _apply_skills_patch(skills_section, patch.get("skills"))
    if exp_items:
        _apply_role_titles_patch(exp_items, patch.get("experience_role_titles"))
        _apply_top_bullets_patch(exp_items, patch.get("top_experience_bullets"))
    return tailored


def tailor_resume(state: WorkflowState) -> dict:
    """Tailor resume content to the JD when dynamic_resume mode is on; no-op otherwise."""
    if not state.get("dynamic_resume"):
        return {}

    logger.info("Node: tailor_resume — tailoring resume to job description")
    job_description = state.get("job_description") or ""
    content = state.get("resume_content") or {}

    patch = _tailor_patch_via_llm(job_description, content)
    if not isinstance(patch, dict):
        logger.warning("Resume tailoring failed; keeping original resume content")
        return {}

    tailored = _apply_patch(content, patch)
    target = str(patch.get("target_job_title") or "").strip()
    logger.info("Resume tailored for target role: %s", target or "(unspecified)")

    result: dict = {"resume_content": tailored}
    if target:
        result["target_job_title"] = target
    return result
