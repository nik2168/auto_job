"""State schema for the email generation workflow."""

from typing import TypedDict


class EmailContent(TypedDict):
    """Proposal email content for output as email.json."""

    subject: str
    body: str
    to_placeholder: str


class WorkflowState(TypedDict, total=False):
    """State passed between LangGraph nodes."""

    job_description: str
    resume_content: dict
    email_content: EmailContent
    output_dir: str
    output_email_path: str
    errors: list[str]
    dynamic_resume: bool  # when True, tailor_resume adapts resume_content to the JD and a per-JD PDF is built
    tailored_resume_pdf_path: str
    target_job_title: str
    send_email: bool  # when True, after write_outputs run send_email node
    send_email_result: str
    send_email_recipients: list[str]
    send_email_error: str
