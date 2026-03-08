"""State schema for the resume refinement and email generation workflow."""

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
    refined_resume_content: dict
    email_content: EmailContent
    output_dir: str
    output_resume_path: str
    output_email_path: str
    output_compare_path: str
    errors: list[str]
    send_email: bool  # when True, after write_outputs run send_email node
    send_email_result: str
    send_email_recipients: list[str]
    send_email_error: str
