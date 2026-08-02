"""Node: generate proposal email — LLM-powered with static fallback."""

import json
import logging
import re
from datetime import date

from langchain_core.messages import HumanMessage, SystemMessage

from src.lib.config import get_llm
from src.states import EmailContent, WorkflowState

logger = logging.getLogger(__name__)

# Markdown link syntax used in resume bullets, e.g. [PGRS](https://pgrs.ap.gov.in)
_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_EMAILISH = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_YEAR = re.compile(r"([A-Za-z]{3,9})[a-z]*\.?\s*,?\s*(\d{4})")

_FALLBACK_EMAIL: EmailContent = {
    "subject": "Application for Position",
    "body": "Dear Hiring Team,\n\nPlease find my resume attached for your consideration.\n\nBest regards,",
    "to_placeholder": "Hiring Team",
}


def _clean_placeholder(value: str | None) -> str:
    """Salutation text only — never an email address, never a gendered guess."""
    text = (value or "").strip().rstrip(",")
    if not text or _EMAILISH.search(text):
        return "Hiring Team"
    if re.fullmatch(r"(?:hello|hi|dear)?\s*(?:sir|ma'?a?m)(?:\s*(?:or|/)\s*(?:sir|ma'?a?m))?", text, re.I):
        return "Hiring Team"
    return text


def _ensure_salutation(body: str, placeholder: str) -> str:
    """Guarantee the body opens with a greeting (the model often omits it)."""
    body = body.lstrip()
    if re.match(r"(dear|hello|hi)\b", body, re.I):
        return body
    return f"Dear {placeholder},\n\n{body}"


def _ensure_signoff(body: str, content: dict) -> str:
    """Guarantee the body closes with name + contact (the model often omits it)."""
    name = content.get("name", "")
    contact = content.get("contact", {})
    email = contact.get("email", "")
    mobile = contact.get("mobile", "")
    if not name:
        return body
    # The resume renders the name in caps; an email sign-off should not shout.
    if name.isupper():
        name = name.title()

    tail = body[-400:].lower()
    if re.search(r"(best regards|regards|sincerely|thanks)\b", tail) and name.lower() in tail:
        return body

    signoff = f"Best regards,\n{name}"
    if email or mobile:
        signoff += "\n" + " | ".join(x for x in (email, mobile) if x)
    return f"{body.rstrip()}\n\n{signoff}"


def _strip_markup(text: str) -> str:
    """Remove **bold** and [label](url) markers so raw markup never reaches the LLM."""
    return _MD_LINK.sub(r"\1", str(text)).replace("**", "")


def _parse_month_year(token: str) -> date | None:
    m = _MONTH_YEAR.search(token)
    if not m:
        return None
    month = _MONTHS.get(m.group(1)[:3].lower())
    return date(int(m.group(2)), month, 1) if month else None


def _years_of_experience(content: dict, today: date | None = None) -> str | None:
    """Compute total professional experience from the resume's experience date ranges.

    Merges overlapping roles so concurrent positions are not double counted.
    Returns a phrase like "around 2 years", or None if no date range parses —
    in which case the prompt omits the claim rather than letting the model guess.
    """
    today = today or date.today()
    spans: list[tuple[date, date]] = []
    for section in content.get("sections") or []:
        if section.get("type") != "experience":
            continue
        for item in section.get("items") or []:
            raw = str(item.get("date", ""))
            # Split on en-dash, em-dash or hyphen; month names never contain them.
            halves = re.split(r"\s*[–—-]\s*", raw, maxsplit=1)
            start = _parse_month_year(halves[0]) if halves else None
            if not start:
                continue
            tail = halves[1] if len(halves) > 1 else ""
            end = today if re.search(r"present|current|now", tail, re.I) else _parse_month_year(tail)
            spans.append((start, end or start))

    if not spans:
        return None

    # Career span: first role start -> latest end. Short gaps between jobs are not
    # subtracted (standard convention), and overlapping roles cannot double count.
    start = min(s for s, _ in spans)
    end = max(e for _, e in spans)
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if months < 12:
        return f"around {max(months, 1)} months"
    years = months / 12
    rounded = round(years * 2) / 2  # nearest half year
    label = f"{rounded:g}"
    return f"around {label} year" + ("" if rounded == 1 else "s")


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
    # Resume renders the name in caps for the PDF header; emails should not shout.
    display_name = content.get("name", "")
    parts.append(f"Name: {display_name.title() if display_name.isupper() else display_name}")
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
                    location = f", {exp['location']}" if exp.get("location") else ""
                    parts.append(
                        f"  {exp.get('role', '')} at {exp.get('company', '')}{location} ({exp.get('date', '')})"
                    )
                    for b in exp.get("bullets", []):
                        parts.append(f"    - {_strip_markup(b)}")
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
                        parts.append(f"    - {_strip_markup(b)}")
            else:
                for a in items:
                    parts.append(f"  - {_strip_markup(a)}")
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
                parts.append(f"    - {_strip_markup(b)}")
    achievements = content.get("achievements") or []
    if achievements:
        parts.append("Achievements:")
        for a in achievements:
            parts.append(f"  - {_strip_markup(a)}")
    projects = content.get("projects", [])
    if projects:
        parts.append("Projects:")
        for p in projects:
            parts.append(f"  {p.get('title', '')}")
            for b in p.get("bullets", []):
                parts.append(f"    - {_strip_markup(b)}")
    return "\n".join(parts)


def _generate_email_via_llm(
    job_description: str, content: dict, job_title: str, company: str
) -> EmailContent | None:
    """Generate email via LLM from job requirements and resume; no fixed template."""
    resume_text = _format_resume_for_llm(content)
    years_experience = _years_of_experience(content)

    system_prompt = (
        "You write job application emails on behalf of a candidate. The candidate's resume "
        "is attached to the email you are writing.\n\n"
        "GROUNDING — this rule overrides every other instruction:\n"
        "- Use ONLY facts that appear in the RESUME section of the user message.\n"
        "- Never invent metrics, numbers, employers, job titles, tools, degrees, certifications, "
        "awards, or activity counts (for example: do not claim solved coding problems, "
        "contest rankings, or open-source contributions unless the resume states them).\n"
        "- If the job description asks for a skill or experience the resume does not show, "
        "stay silent about it. Do not claim it and do not apologise for it.\n"
        "- Every number you write must appear verbatim in the resume.\n\n"
        "EXPERIENCE:\n"
        "- State the candidate's experience exactly as given in the 'Years of experience' field.\n"
        "- Never adjust that figure up or down to match what the job description asks for. "
        "If the role asks for more years than the candidate has, do not mention the gap and do not "
        "restate the number a second time — instead give the strongest evidence of scope and "
        "ownership from the resume (production systems, scale, users, data volume).\n\n"
        "SALUTATION — the FIRST LINE of the body, always. Never omit it and never rely on "
        "to_placeholder to carry it:\n"
        "- If the job description names a specific recruiter or hiring manager, address them by name "
        "(for example 'Dear Priya,').\n"
        "- Otherwise use exactly 'Dear Hiring Team,'.\n"
        "- Never guess or infer the recipient's gender. Never write 'Sir', 'Madam', or 'Sir or Madam'. "
        "Never put an email address in the salutation.\n\n"
        "SUBJECT:\n"
        "- If the job description specifies a required subject line or applying format "
        "(including any 'Suggested Subject' line), reproduce it EXACTLY as written.\n"
        "- Otherwise use: Application for <role> - <candidate name>.\n\n"
        "BODY — 3 short paragraphs, under 200 words total:\n"
        "1. One or two sentences: who the candidate is, the experience figure, and the core stack "
        "relevant to THIS role. Open with a concrete reference to this specific role, product, or a "
        "requirement named in the job description. Do not open with a generic template sentence.\n"
        "2. The 2-3 most relevant items from the resume, preferring ones with concrete numbers. "
        "Mirror the job description's own terminology where the resume supports it.\n"
        "3. A brief close noting the resume is attached for reference.\n\n"
        "STYLE: plain, formal, direct. No 'excited', 'passionate', 'thrilled', or 'perfect fit'. "
        "No flattery about the company. No em dashes. Vary sentence structure; do not reuse a "
        "stock opening formula.\n\n"
        "CLOSING — required, never omit: after the body paragraphs, include the candidate's "
        "LinkedIn, GitHub and Portfolio links exactly as provided, then a sign-off line "
        "('Best regards,'), the candidate's name, and 'email | mobile' on the next line.\n\n"
        "Output ONLY valid JSON with exactly these keys: subject, body, to_placeholder. "
        "to_placeholder is the salutation text only (e.g. 'Hiring Team' or the recruiter's name) — "
        "never an email address."
    )

    experience_line = (
        f"Years of experience (state this exactly, do not change it): {years_experience}"
        if years_experience
        else "Years of experience: not stated — do NOT mention any number of years."
    )

    user_prompt = (
        f"JOB DESCRIPTION:\n{job_description}\n\n"
        f"Target role: {job_title}\n"
        f"Company: {company}\n"
        f"{experience_line}\n\n"
        f"RESUME (the only source of facts you may use):\n{resume_text}\n\n"
        "Write the application email. Output JSON with keys: subject, body, to_placeholder."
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
        placeholder = _clean_placeholder(data.get("to_placeholder"))
        # Assemble in a fixed order so a sent email always has a greeting,
        # the links block, and a sign-off, regardless of what the model returned.
        body = _ensure_salutation(data["body"], placeholder)
        body = _append_contact_links(body, content)
        body = _ensure_signoff(body, content)
        return {
            "subject": data["subject"],
            "body": body,
            "to_placeholder": placeholder,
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

    # Computed from the resume so the fallback can never contradict the LLM path.
    years = _years_of_experience(content)
    experience_clause = f"With {years} of experience" if years else "With experience"

    subject = f"Application for {job_title} - {name}"
    body = (
        f"Dear Hiring Team,\n\n"
        f"I am writing to apply for the {job_title} position at {company}. "
        f"{experience_clause} in AI-powered backends, full-stack development, "
        f"and analytics systems, I believe my background fits what this role requires.\n\n"
        f"Please find my resume attached for your reference. I would welcome the opportunity "
        f"to discuss how my background aligns with your needs.\n\n"
        f"Best regards,\n"
        f"{name}\n"
        f"{email} | {mobile}"
    )

    return {
        "subject": subject,
        "body": _append_contact_links(body, content),
        "to_placeholder": "Hiring Team",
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
