"""Node: generate proposal email from job and resume."""

import json
import logging

from langchain_core.messages import HumanMessage, SystemMessage

from src.lib.config import get_llm
from src.states import EmailContent, WorkflowState
from src.utils.resume_data import resume_content_to_raw_text

logger = logging.getLogger(__name__)

_FALLBACK_EMAIL: EmailContent = {
    "subject": "Application for Position",
    "body": "Dear Hiring Manager,\n\nPlease find my resume attached for your consideration.\n\nBest regards,",
    "to_placeholder": "Hiring Manager",
}


def _generate_proposal_email(job_description: str, resume_text: str) -> EmailContent:
    """Generate subject and body for a proposal email. Returns fallback on LLM or parse failure."""
    llm = get_llm()
    system = (
        "You are a professional job applicant. Write a short, professional proposal email "
        "to apply for the job. Include: brief greeting, why you're interested, 1–2 key fit points, "
        "and a closing that mentions the attached resume. Be concise and formal."
    )
    user = (
        f"Job description:\n{job_description[:3500]}\n\n"
        f"Candidate resume (summary):\n{resume_text[:3000]}\n\n"
        "Provide the email in this exact JSON format only, no other text:\n"
        '{"subject": "...", "body": "...", "to_placeholder": "Hiring Manager"}'
    )
    try:
        response = llm.invoke([SystemMessage(content=system), HumanMessage(content=user)])
        text = response.content if hasattr(response, "content") else str(response)
        text = text.strip()
        if "```" in text:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                text = text[start:end]
        email_content = json.loads(text)
        email_content.setdefault("to_placeholder", "Hiring Manager")
        logger.info("Email generated: subject=%s", (email_content.get("subject") or "")[:50])
        return email_content
    except (json.JSONDecodeError, Exception) as e:
        logger.warning("Email generation fallback due to: %s", e)
        return _FALLBACK_EMAIL.copy()


def generate_email(state: WorkflowState) -> dict:
    """Generate proposal email (subject + body) from job description and refined resume."""
    logger.info("Node: generate_email — generating proposal email")
    job_description = state.get("job_description") or ""
    refined_content = state.get("refined_resume_content") or state.get("resume_content") or {}
    resume_text = resume_content_to_raw_text(refined_content)

    email_content = _generate_proposal_email(job_description, resume_text)
    return {"email_content": email_content}
