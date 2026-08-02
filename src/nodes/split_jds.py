"""Split a master job-description batch file into individual jd_<slug>.txt files via LLM."""

import json
import logging
import re
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage

from src.lib.config import get_llm, settings

logger = logging.getLogger(__name__)

_JD_GLOB = "jd_*.txt"


def _strip_json_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", "", text)
    text = re.sub(r"\s+", "_", text)
    return text or "job"


def _dedupe_slug(base: str, used: set[str]) -> str:
    slug = base or "job"
    if slug not in used:
        used.add(slug)
        return slug
    n = 2
    while f"{slug}_{n}" in used:
        n += 1
    unique = f"{slug}_{n}"
    used.add(unique)
    return unique


def _bullet_section(header: str, items: list[str]) -> list[str]:
    if not items:
        return []
    lines = [header]
    for item in items:
        item = str(item).strip()
        if item:
            lines.append(f"✔ {item}")
    return lines


def _format_jd_text(job: dict) -> str:
    """Build standardized JD text matching existing input/jd_*.txt format."""
    company = str(job.get("company", "")).strip()
    role = str(job.get("role", "")).strip()

    intro = str(job.get("intro", "")).strip()
    if not intro:
        intro = f"{company} is hiring for the {role} role."

    lines = [
        f"🚀 Hiring: {role} – {company}",
        intro,
    ]

    field_labels = [
        ("Role", "role"),
        ("Experience", "experience"),
        ("Location", "location"),
        ("Company", "company"),
        ("Work Type", "work_type"),
        ("Package", "package"),
    ]
    for label, key in field_labels:
        value = str(job.get(key, "")).strip()
        if value:
            lines.append(f"🔹 {label}: {value}")

    lines.extend(_bullet_section("💡 Why This Fits:", job.get("why_it_fits") or []))
    lines.extend(_bullet_section("💡 Key Responsibilities:", job.get("responsibilities") or []))
    lines.extend(_bullet_section("🧠 Required Skills:", job.get("required_skills") or []))
    lines.extend(_bullet_section("➕ Good to Have:", job.get("good_to_have") or []))

    email = str(job.get("email", "")).strip()
    lines.append("📩 Apply / Reach Out:")
    if email:
        lines.append("Send your updated resume to:")
        lines.append(f"📧 {email}")
    else:
        lines.append("Apply via LinkedIn or the company career portal (no direct email listed).")

    suggested_subject = str(job.get("suggested_subject", "")).strip()
    if suggested_subject:
        lines.append(f"💡 Suggested Subject: {suggested_subject}")

    tags = job.get("tags") or []
    tag_line = " ".join(str(t).strip() for t in tags if str(t).strip())
    if not tag_line:
        tag_line = "#Hiring #Remote"
    lines.append("🏷️ Tags (for automation/logging)")
    lines.append(tag_line)

    return "\n".join(lines) + "\n"


def _extract_jobs_via_llm(master_text: str) -> list[dict] | None:
    """Use local LLM to extract structured job listings from batch text."""
    system_prompt = (
        "You extract job listings from a batch of hiring posts. "
        "Return ONLY valid JSON with a top-level 'jobs' array. "
        "Each job object must include: filename_slug (lowercase_snake_case, e.g. cloudsoft_mern), "
        "company, role, email (exact apply address if present, else empty string), "
        "experience, location, work_type, package (optional), intro (one-sentence summary), "
        "why_it_fits (array of strings), responsibilities (array), required_skills (array), "
        "good_to_have (array), tags (array of hashtags like #Hiring #MERN). "
        "Extract every distinct company/role listing. Preserve email casing exactly as written. "
        "Infer reasonable skills and responsibilities from the post when not explicit."
    )

    user_prompt = (
        "Extract all job listings from this batch:\n\n"
        f"{master_text}\n\n"
        'Output JSON: {"jobs": [...]}'
    )

    try:
        llm = get_llm()
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
        data = json.loads(_strip_json_fences(response.content))
        jobs = data.get("jobs")
        if not isinstance(jobs, list):
            logger.warning("LLM split returned no jobs array")
            return None
        return jobs
    except Exception as e:
        logger.error("LLM JD split failed: %s", e)
        return None


def _clear_existing_jd_files(input_dir: Path) -> None:
    for path in input_dir.glob(_JD_GLOB):
        path.unlink()
        logger.info("Removed old split JD: %s", path.name)


def _write_split_files(jobs: list[dict], input_dir: Path) -> list[Path]:
    used_slugs: set[str] = set()
    written: list[Path] = []

    for job in jobs:
        company = str(job.get("company", "")).strip()
        role = str(job.get("role", "")).strip()
        if not company or not role:
            logger.warning("Skipping job missing company or role: %s", job)
            continue

        raw_slug = str(job.get("filename_slug", "")).strip() or _slugify(f"{company}_{role}")
        slug = _dedupe_slug(_slugify(raw_slug), used_slugs)
        path = input_dir / f"jd_{slug}.txt"
        path.write_text(_format_jd_text(job), encoding="utf-8")
        written.append(path)
        logger.info("Wrote split JD: %s", path.name)

    return written


def delete_split_jd(path: Path) -> None:
    """Remove a split JD file after its email has been sent."""
    if not path.name.startswith("jd_") or path.suffix != ".txt":
        logger.warning("Refusing to delete non-split JD path: %s", path.name)
        return
    if path.exists():
        path.unlink()
        logger.info("Deleted split JD after send: %s", path.name)


def clear_master_jd() -> None:
    """Clear the master batch JD file once all split JDs have been processed."""
    master_path = settings.input_dir / settings.job_description_filename
    if master_path.exists():
        master_path.write_text("", encoding="utf-8")
        logger.info("Cleared master JD file: %s", master_path.name)


def split_master_jd_if_present() -> list[Path]:
    """If master JD batch file exists, split it into jd_*.txt files. Returns written paths."""
    master_path = settings.input_dir / settings.job_description_filename
    if not master_path.exists():
        logger.info("No master JD at %s — using existing jd_*.txt files", master_path.name)
        return []

    master_text = master_path.read_text(encoding="utf-8").strip()
    if not master_text:
        logger.warning("Master JD file is empty: %s", master_path.name)
        return []

    logger.info("Splitting master JD: %s", master_path.name)
    jobs = _extract_jobs_via_llm(master_text)
    if not jobs:
        logger.error("Failed to extract jobs from %s", master_path.name)
        return []

    _clear_existing_jd_files(settings.input_dir)
    written = _write_split_files(jobs, settings.input_dir)
    logger.info(
        "Split %d job(s) from %s -> %s",
        len(written),
        master_path.name,
        ", ".join(p.name for p in written) or "(none)",
    )
    return written
