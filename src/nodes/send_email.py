"""Node: extract email addresses from job description and send the generated proposal email to them."""

import logging
import re
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from src.lib.config import settings
from src.states import WorkflowState

logger = logging.getLogger(__name__)

# Match typical email addresses in text (RFC 5322-style local@domain)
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
    resume_pdf_path: str | None = None,
) -> bool:
    """Send a single email to all recipients (To: first, rest BCC for privacy). Attaches resume PDF if path given and exists.

    Returns True if the message was actually handed to the SMTP server, False if
    the send was skipped. Callers must not treat a skip as a successful send —
    the graph deletes the source JD file on success.
    """
    if not settings.smtp_host or not settings.from_email:
        logger.warning("SMTP not configured (SMTP_HOST / FROM_EMAIL); skipping send")
        return False

    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"] = settings.from_email
    msg["To"] = to_addresses[0] if to_addresses else ""
    if len(to_addresses) > 1:
        msg["Bcc"] = ", ".join(to_addresses[1:])

    msg.attach(MIMEText(body, "plain", "utf-8"))

    if resume_pdf_path:
        path = settings.base_dir / resume_pdf_path
        if path.exists():
            with open(path, "rb") as f:
                part = MIMEApplication(f.read(), _subtype="pdf")
            part.add_header("Content-Disposition", "attachment", filename=path.name)
            msg.attach(part)
            logger.info("Attached resume: %s", path)
        else:
            # The body asserts the resume is attached; sending without it would
            # be worse than not sending at all.
            logger.error("Resume PDF not found at %s; skipping send", path)
            return False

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
    return True


def send_email(state: WorkflowState) -> dict:
    """Extract emails from job description and send the generated proposal email."""
    logger.info("Node: send_email — extracting addresses from job description and sending email")

    job_description = state.get("job_description") or ""
    email_content = state.get("email_content")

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
        delivered = _send_via_smtp(
            to_addresses=to_addresses,
            subject=subject,
            body=body,
            resume_pdf_path=state.get("tailored_resume_pdf_path") or settings.resume_pdf_path or None,
        )
        if not delivered:
            # Not "sent": the graph deletes the source JD only on a real send.
            return {"send_email_result": "not_sent"}
        return {"send_email_result": "sent", "send_email_recipients": to_addresses}
    except Exception as e:
        logger.exception("Failed to send email: %s", e)
        return {"send_email_result": "error", "send_email_error": str(e)}
