"""LangGraph workflow: tailor resume -> generate email -> write outputs [-> send_email], looped per JD file.

Node connection diagram (per JD):

    [START]
        |
        v
  +---------------+     +----------------+     +---------------+     send_email?    +------------+
  | tailor_resume | --> | generate_email | --> | write_outputs | --> yes ---------->| send_email |--> END
  +---------------+     +----------------+     +---------------+     no --> END     +------------+

run_workflow() loads input_resume.json once, optionally splits input/jd.txt
into jd_*.txt via LLM, globs input/jd_*.txt, then invokes the graph once per JD file.
tailor_resume is a no-op unless dynamic_resume mode is on (`python -m src.graph dynamic`);
in dynamic mode it adapts the resume to each JD and write_outputs builds a per-JD PDF
that send_email attaches instead of the static RESUME_PDF_PATH.
"""

import json
import logging
import re
import sys
from pathlib import Path

from langgraph.graph import END, StateGraph

from src.nodes import generate_email, send_email, tailor_resume, write_outputs
from src.nodes.generate_email import _extract_job_info
from src.nodes.send_email import _extract_emails
from src.nodes.split_jds import clear_master_jd, delete_split_jd, split_master_jd_if_present
from src.lib.config import settings
from src.states import WorkflowState

logger = logging.getLogger(__name__)


def _after_write_route(state: WorkflowState) -> str:
    """After write_outputs: go to send_email if send_email flag is set, else END."""
    return "send_email" if state.get("send_email") else "end"


def _slugify(text: str) -> str:
    """Convert text to a filesystem-safe slug: lowercase, underscores, no special chars."""
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", "", text)
    text = re.sub(r"\s+", "_", text)
    return text or "job"


def _next_output_dir(base_dir: Path, slug: str) -> Path:
    """Find the next available output directory: base_dir/<slug>_<N>/."""
    n = 1
    while True:
        candidate = base_dir / f"{slug}_{n}"
        if not candidate.exists():
            return candidate
        n += 1


def build_graph():
    """Build and compile the email generation graph."""
    logger.info("Building workflow graph")
    graph = StateGraph(WorkflowState)

    graph.add_node("tailor_resume", tailor_resume)
    graph.add_node("generate_email", generate_email)
    graph.add_node("write_outputs", write_outputs)
    graph.add_node("send_email", send_email)

    graph.set_entry_point("tailor_resume")
    graph.add_edge("tailor_resume", "generate_email")
    graph.add_edge("generate_email", "write_outputs")
    graph.add_conditional_edges("write_outputs", _after_write_route, {"send_email": "send_email", "end": END})
    graph.add_edge("send_email", END)

    return graph.compile()


def _email_was_sent(result: dict) -> bool:
    return result.get("send_email_result") == "sent"


def _review_and_maybe_send(result: dict, jd_name: str) -> None:
    """Show email review in terminal and prompt 1=Send, 2=Reject; send only if user approves."""
    email_content = result.get("email_content") or {}
    job_description = result.get("job_description") or ""
    subject = email_content.get("subject", "")
    body = email_content.get("body", "")
    to_addresses = _extract_emails(job_description)

    resume_path_str = result.get("tailored_resume_pdf_path") or settings.resume_pdf_path or ""
    resume_full = (settings.base_dir / resume_path_str) if resume_path_str else None
    resume_display = str(resume_full) if resume_full else "(none)"
    if resume_full and not resume_full.exists():
        resume_display += " (file not found)"

    print("\n" + "=" * 60)
    print(f"REVIEW — {jd_name}")
    print("=" * 60)
    print(f"Subject: {subject}")
    print(f"To: {', '.join(to_addresses) if to_addresses else '(no addresses)'}")
    print(f"Resume attachment: {resume_display}")
    if result.get("target_job_title"):
        print(f"Resume tailored for: {result['target_job_title']}")
    print("-" * 60)
    print("Body:")
    print(body)
    print("-" * 60)

    while True:
        choice = input("1. Send  2. Reject  [1/2]: ").strip()
        if choice == "1":
            result.update(send_email(result))
            break
        if choice == "2":
            logger.info("Rejected sending for %s", jd_name)
            break
        print("Please enter 1 or 2.")
    print()


def run_workflow(
    send_email_flag: bool = False,
    email_check_mode: bool = False,
    dynamic_resume: bool = False,
) -> list[dict]:
    """Run the workflow for each JD file in input/ and return list of final states.
    If email_check_mode is True, run without sending then prompt to review and send each email.
    If dynamic_resume is True, tailor the resume to each JD and attach a per-JD generated PDF."""
    # Load resume content once
    resume_path = settings.input_dir / settings.resume_content_filename
    if not resume_path.exists():
        logger.error("Resume file not found: %s", resume_path)
        return []

    with open(resume_path, encoding="utf-8") as f:
        resume_content = json.load(f)
    logger.info("Loaded resume from %s", resume_path)

    split_master_jd_if_present()

    # Glob split JD files (master jd.txt is never processed directly)
    jd_files = sorted(str(p) for p in settings.input_dir.glob("jd_*.txt"))
    if not jd_files:
        logger.error("No jd_*.txt job description files found in %s", settings.input_dir)
        return []

    logger.info("Found %d job description file(s): %s", len(jd_files), [Path(f).name for f in jd_files])

    app = build_graph()
    results = []
    emails_sent_count = 0
    # In check mode we never auto-send; we prompt after each JD
    use_send_flag = send_email_flag and not email_check_mode

    for jd_file in jd_files:
        jd_path = Path(jd_file)
        jd_text = jd_path.read_text(encoding="utf-8").strip()
        if not jd_text:
            logger.warning("Skipping empty JD file: %s", jd_path.name)
            continue

        # Extract job title for directory naming
        job_title, _ = _extract_job_info(jd_text)
        slug = _slugify(job_title)
        output_dir = _next_output_dir(settings.output_dir, slug)

        logger.info("Processing JD: %s -> %s", jd_path.name, output_dir.name)

        initial: WorkflowState = {
            "job_description": jd_text,
            "resume_content": resume_content,
            "output_dir": str(output_dir),
            "send_email": use_send_flag,
            "dynamic_resume": dynamic_resume,
        }

        result = app.invoke(initial)
        results.append(result)

        if email_check_mode:
            _review_and_maybe_send(result, jd_path.name)

        if _email_was_sent(result):
            delete_split_jd(jd_path)
            emails_sent_count += 1

        logger.info(
            "Completed: %s -> output_email_path=%s",
            jd_path.name,
            result.get("output_email_path"),
        )

    remaining_splits = list(settings.input_dir.glob("jd_*.txt"))
    if emails_sent_count and not remaining_splits:
        clear_master_jd()

    # Summary
    logger.info("=" * 60)
    logger.info("Processed %d/%d job descriptions", len(results), len(jd_files))
    for r in results:
        logger.info("  %s -> %s", Path(r.get("output_dir", "")).name, r.get("output_email_path", ""))
    logger.info("=" * 60)

    return results


if __name__ == "__main__":
    from src.lib.config import setup_logging
    setup_logging()
    do_send_email = "email" in sys.argv
    email_check_mode = "email-check" in sys.argv
    dynamic_resume = "dynamic" in sys.argv
    run_workflow(send_email_flag=do_send_email, email_check_mode=email_check_mode, dynamic_resume=dynamic_resume)
