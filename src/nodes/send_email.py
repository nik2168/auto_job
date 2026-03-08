"""Node: extract email addresses from job description and send the generated proposal email to them."""

import logging
import re
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from pathlib import Path

from src.lib.config import settings
from src.states import EmailContent, WorkflowState

logger = logging.getLogger(__name__)

# Match typical email addresses in text (RFC 5322–style local@domain)
_EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
)


def _extract_emails(text: str) -> list[str]:
    """Return unique email addresses found in text, in order of first occurrence."""
    seen: set[str] = set()
    out: list[str] = []
    for m in _EMAIL_PATTERN.finditer(text):
        addr = m.group(0).lower()
        if addr not in seen:
            seen.add(addr)
            out.append(addr)
    return out


def _send_via_smtp(
    to_addresses: list[str],
    subject: str,
    body: str,
    attachment_path: str | None = None,
) -> None:
    """Send a single email to all recipients (To: first, rest BCC for privacy). Optionally attach PDF."""
    if not settings.smtp_host or not settings.from_email:
        logger.warning("SMTP not configured (SMTP_HOST / FROM_EMAIL); skipping send")
        return

    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"] = settings.from_email
    msg["To"] = to_addresses[0] if to_addresses else ""
    if len(to_addresses) > 1:
        msg["Bcc"] = ", ".join(to_addresses[1:])

    msg.attach(MIMEText(body, "plain", "utf-8"))

    if attachment_path and Path(attachment_path).exists():
        with open(attachment_path, "rb") as f:
            part = MIMEApplication(f.read(), _subtype="pdf")
        part.add_header("Content-Disposition", "attachment", filename=Path(attachment_path).name)
        msg.attach(part)

    recipients = list(to_addresses)
    use_tls = settings.smtp_use_tls
    port = settings.smtp_port

    with smtplib.SMTP(settings.smtp_host, port) as server:
        if use_tls:
            server.starttls()
        if settings.smtp_user and settings.smtp_password:
            server.login(settings.smtp_user, settings.smtp_password)
        server.sendmail(settings.from_email, recipients, msg.as_string())
    logger.info("Sent email to %d recipient(s): %s", len(recipients), ", ".join(recipients[:3]) + ("..." if len(recipients) > 3 else ""))


def send_email(state: WorkflowState) -> dict:
    """Extract emails from job description and send the generated proposal email (and optional PDF) to them."""
    logger.info("Node: send_email — extracting addresses from job description and sending email")

    job_description = state.get("job_description") or ""
    email_content = state.get("email_content")
    output_resume_path = state.get("output_resume_path")

    to_addresses = _extract_emails(job_description)
    if not to_addresses:
        logger.warning("No email addresses found in job description; nothing sent")
        return {"send_email_result": "no_recipients"}

    if not email_content:
        logger.warning("No email_content in state (e.g. email.json not produced); nothing sent")
        return {"send_email_result": "no_content"}

    subject = email_content.get("subject") or "Application"
    body = email_content.get("body") or "Please see attached resume."

    try:
        _send_via_smtp(
            to_addresses=to_addresses,
            subject=subject,
            body=body,
            attachment_path=output_resume_path,
        )
        return {"send_email_result": "sent", "send_email_recipients": to_addresses}
    except Exception as e:
        logger.exception("Failed to send email: %s", e)
        return {"send_email_result": "error", "send_email_error": str(e)}
