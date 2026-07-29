"""Node: generate proposal email — LLM-powered with static fallback."""

import json
import logging
import re

from langchain_core.messages import HumanMessage, SystemMessage

from src.lib.config import get_llm
from src.states import EmailContent, WorkflowState

logger = logging.getLogger(__name__)

_FALLBACK_EMAIL: EmailContent = {
    "subject": "Application for Position",
    "body": "Dear Hiring Manager,\n\nPlease find my resume attached for your consideration.\n\nBest regards,",
    "to_placeholder": "Hiring Manager",
}


def _contact_links_block(content: dict) -> str:
    """Format LinkedIn, GitHub, and portfolio links for email body."""
    contact = content.get("contact", {})
    linkedin = contact.get("linkedin_url", "")
    github = contact.get("github_url") or (
        f"https://github.com/{contact['github_handle']}" if contact.get("github_handle") else ""
    )
    portfolio = contact.get("portfolio_url", "")

    lines: list[str] = []
    if linkedin:
        lines.extend(["LinkedIn -", linkedin, ""])
    if github:
        lines.extend(["My Projects Github link -", github, ""])
    if portfolio:
        lines.extend(["Portfolio Website -", portfolio])
    return "\n".join(lines).strip()


def _append_contact_links(body: str, content: dict) -> str:
    """Append contact links to email body if not already present."""
    block = _contact_links_block(content)
    if not block:
        return body

    body = body.rstrip()
    for url in (content.get("contact", {}).get("linkedin_url", ""), content.get("contact", {}).get("github_url", ""), content.get("contact", {}).get("portfolio_url", "")):
        if url and url in body:
            return body
    return f"{body}\n\n{block}"


def _format_resume_for_llm(content: dict) -> str:
    """Format full resume content as text for the LLM (sections schema)."""
    parts = []
    parts.append(f"Name: {content.get('name', '')}")
    contact = content.get("contact", {})
    parts.append(f"Contact: {contact.get('email', '')} | {contact.get('mobile', '')}")
    links = _contact_links_block(content)
    if links:
        parts.append(f"Links:\n{links}")

    sections = content.get("sections")
    if sections:
        for section in sections:
            title = section.get("title") or section.get("type", "Section")
            items = section.get("items") or []
            sec_type = section.get("type", "bullets")
            parts.append(f"{title}:")
            if sec_type == "experience":
                for exp in items:
                    parts.append(
                        f"  {exp.get('role', '')} at {exp.get('company', '')} ({exp.get('date', '')})"
                    )
                    for b in exp.get("bullets", []):
                        parts.append(f"    - {str(b).replace('**', '')}")
            elif sec_type == "education":
                for edu in items:
                    parts.append(
                        f"  {edu.get('institution', '')} — {edu.get('degree', '')} ({edu.get('date', '')})"
                    )
                    if edu.get("course_work"):
                        parts.append(f"    Course Work: {edu['course_work']}")
            elif sec_type == "skills":
                for row in items:
                    if isinstance(row, (list, tuple)) and len(row) >= 2:
                        parts.append(f"  {row[0]}{row[1]}")
                    else:
                        parts.append(f"  {row}")
            elif sec_type == "projects":
                for p in items:
                    parts.append(f"  {p.get('title', '')}")
                    for b in p.get("bullets", []):
                        parts.append(f"    - {str(b).replace('**', '')}")
            else:
                for a in items:
                    parts.append(f"  - {str(a).replace('**', '')}")
        return "\n".join(parts)

    # Legacy flat schema fallback
    summary = content.get("summary", "")
    if summary:
        parts.append(f"Summary: {summary}")
    edu = content.get("education", {})
    if edu:
        parts.append(
            f"Education: {edu.get('institution', '')} — {edu.get('degree', '')} ({edu.get('date', '')})"
        )
    skills = content.get("skills", [])
    if skills:
        parts.append("Skills:")
        for label, value in skills:
            parts.append(f"  {label} {value}")
    experience = content.get("experience", [])
    if experience:
        parts.append("Experience:")
        for exp in experience:
            parts.append(f"  {exp.get('role', '')} at {exp.get('company', '')} ({exp.get('date', '')})")
            for b in exp.get("bullets", []):
                parts.append(f"    - {str(b).replace('**', '')}")
    achievements = content.get("achievements") or []
    if achievements:
        parts.append("Achievements:")
        for a in achievements:
            parts.append(f"  - {str(a).replace('**', '')}")
    projects = content.get("projects", [])
    if projects:
        parts.append("Projects:")
        for p in projects:
            parts.append(f"  {p.get('title', '')}")
            for b in p.get("bullets", []):
                parts.append(f"    - {str(b).replace('**', '')}")
    return "\n".join(parts)


def _generate_email_via_llm(
    job_description: str, content: dict, job_title: str, company: str
) -> EmailContent | None:
    """Generate email via LLM from job requirements and resume; no fixed template."""
    name = content.get("name", "Nikhil Koshal")
    contact = content.get("contact", {})
    email = contact.get("email", "")
    mobile = contact.get("mobile", "")
    resume_text = _format_resume_for_llm(content)

    system_prompt = (
        "You are writing a professional job application email. "
        "Generate the email specific to the job description and skills from resume. don't use exicited keyword, write in simple and formal language. "
        "Use proper grammar and punctuation, define name, years of experience, skills & tech stack in only 2-3 lines strictly."
        "Use Hello Sir or Mam based on the recruiter's gender via mail id of recruiter, in starting of body of email. "
        "Highlight relevant skills, experience, achievements, and projects from the resume that match "
        "Before the sign-off, include the candidate's LinkedIn, GitHub, and Portfolio links exactly as provided. "
        "End the body with a sign-off that includes the candidate's name and contact (email | mobile). "
        "Attach the candidate's resume PDF to the email -> mention that resume is attached for your reference. "
        "Output ONLY valid JSON with these keys: subject, body, to_placeholder (e.g. Hello Sir / Mam or recruiter name)."
    )

    user_prompt = (
        f"Job description:\n{job_description}\n\n"
        f"Extracted role: {job_title} at {company}\n\n"
        f"Candidate resume:\n{resume_text}\n\n"
        "Generate the application email as JSON (subject, body, to_placeholder)."
    )

    try:
        llm = get_llm()
        response = llm.invoke([
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ])
        text = response.content.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        data = json.loads(text)
        return {
            "subject": data["subject"],
            "body": _append_contact_links(data["body"], content),
            "to_placeholder": data.get("to_placeholder", "Hiring Manager"),
        }
    except Exception as e:
        logger.warning("LLM email generation failed: %s", e)
        return None


def _extract_job_info(job_description: str) -> tuple[str, str]:
    """Extract job title and company from job description using simple heuristics."""
    job_title = "the open position"
    company = "your organization"

    lines = [ln.strip() for ln in job_description.strip().split("\n") if ln.strip()]
    if not lines:
        return job_title, company

    # Try first line as job title
    first_line = lines[0]
    # Common patterns: "Software Engineer at Google", "Role: AI Engineer", "Job Title: ..."
    for pattern in [
        r"(?:job\s*title|role|position)\s*[:\-–]\s*(.+)",
        r"^(.+?)\s+(?:at|@|-|–)\s+(.+)$",
    ]:
        m = re.match(pattern, first_line, re.IGNORECASE)
        if m:
            job_title = m.group(1).strip()
            if m.lastindex and m.lastindex >= 2:
                company = m.group(2).strip()
            return job_title, company

    # If first line is short enough, treat it as the job title
    if len(first_line) < 80:
        job_title = first_line

    # Try to find company from "Company:", "at <company>", or "About <company>"
    for line in lines[1:10]:
        for pat in [
            r"(?:company|organization|employer)\s*[:\-–]\s*(.+)",
            r"(?:about|join)\s+(.+?)(?:\s*[-–!.]|$)",
        ]:
            m = re.match(pat, line, re.IGNORECASE)
            if m:
                company = m.group(1).strip()
                return job_title, company

    return job_title, company


def _build_email(job_description: str, content: dict) -> EmailContent:
    """Build a professional static email from job description and resume content."""
    job_title, company = _extract_job_info(job_description)
    name = content.get("name", "Nikhil Koshal")
    contact = content.get("contact", {})
    email = contact.get("email", "")
    mobile = contact.get("mobile", "")

    subject = f"Application for {job_title} — {name}"
    body = (
        f"Dear Hiring Manager,\n\n"
        f"I am writing to express my interest in the {job_title} position at {company}. "
        f"With 2 years of experience in AI-powered backends, cross-platform development, "
        f"and analytics systems — including leading state-level government projects — I am "
        f"confident in my ability to contribute meaningfully to your team.\n\n"
        f"Please find my resume attached for your review. I would welcome the opportunity "
        f"to discuss how my background aligns with your needs.\n\n"
        f"Best regards,\n"
        f"{name}\n"
        f"{email} | {mobile}"
    )

    return {
        "subject": subject,
        "body": _append_contact_links(body, content),
        "to_placeholder": "Hiring Manager",
    }


def generate_email(state: WorkflowState) -> dict:
    """Generate proposal email — try LLM first, fall back to static template."""
    logger.info("Node: generate_email — generating professional email")
    job_description = state.get("job_description") or ""
    content = state.get("resume_content") or {}

    job_title, company = _extract_job_info(job_description)

    # Try LLM-powered generation first
    email_content = _generate_email_via_llm(job_description, content, job_title, company)
    if email_content:
        logger.info("Email generated via LLM: subject=%s", email_content.get("subject", "")[:50])
        return {"email_content": email_content}

    # Fall back to static template
    logger.info("LLM email failed, using static fallback")
    try:
        email_content = _build_email(job_description, content)
        logger.info("Email generated (static): subject=%s", email_content.get("subject", "")[:50])
    except Exception as e:
        logger.warning("Static email also failed: %s", e)
        email_content = _FALLBACK_EMAIL.copy()
        email_content["body"] = _append_contact_links(email_content["body"], content)

    return {"email_content": email_content}
