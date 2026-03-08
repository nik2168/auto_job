"""LangGraph workflow: load inputs -> load resume content -> refine experience/projects -> generate email -> write outputs [-> send_email].

Node connection diagram:

    [START]
        │
        ▼
  ┌─────────────┐     errors      ┌─────┐
  │ load_inputs │ ───────────────►│ END │
  └──────┬──────┘                 └─────┘
         │ no errors
         ▼
  ┌─────────────────────┐     errors      ┌─────┐
  │ load_resume_content │ ───────────────►│ END │
  └──────────┬──────────┘                 └─────┘
             │ no errors
             ▼
  ┌───────────────┐     ┌─────────────────┐     ┌───────────────┐     send_email?    ┌────────────┐
  │ refine_resume │ ───►│ generate_email  │ ───►│ write_outputs │ ───► yes ─────────►│ send_email │──► END
  └───────────────┘     └─────────────────┘     └───────────────┘     no ──► END      └────────────┘
"""

import logging
import sys

from langgraph.graph import END, StateGraph

from src.nodes import (
    generate_email,
    load_inputs,
    load_resume_content,
    refine_resume,
    send_email,
    write_outputs,
)
from src.states import WorkflowState

logger = logging.getLogger(__name__)


def _has_errors(state: WorkflowState) -> str:
    """Route to 'end' if there are errors, else continue."""
    return "end" if (state.get("errors")) else "continue"


def _after_write_route(state: WorkflowState) -> str:
    """After write_outputs: go to send_email if send_email flag is set, else END."""
    return "send_email" if state.get("send_email") else "end"


def build_graph():
    """Build and compile the resume refinement + email generation graph."""
    logger.info("Building workflow graph")
    graph = StateGraph(WorkflowState)

    graph.add_node("load_inputs", load_inputs)
    graph.add_node("load_resume_content", load_resume_content)
    graph.add_node("refine_resume", refine_resume)
    graph.add_node("generate_email", generate_email)
    graph.add_node("write_outputs", write_outputs)
    graph.add_node("send_email", send_email)

    graph.set_entry_point("load_inputs")
    graph.add_conditional_edges("load_inputs", _has_errors, {"continue": "load_resume_content", "end": END})
    graph.add_conditional_edges("load_resume_content", _has_errors, {"continue": "refine_resume", "end": END})
    graph.add_edge("refine_resume", "generate_email")
    graph.add_edge("generate_email", "write_outputs")
    graph.add_conditional_edges("write_outputs", _after_write_route, {"send_email": "send_email", "end": END})
    graph.add_edge("send_email", END)

    return graph.compile()


def run_workflow(send_email_flag: bool = False) -> dict:
    """Run the workflow and return final state. If send_email_flag is True, run send_email after write_outputs."""
    app = build_graph()
    logger.info("Starting workflow execution")
    initial: WorkflowState = {"send_email": send_email_flag} if send_email_flag else {}
    result = app.invoke(initial)
    logger.info(
        "Workflow finished; output_resume_path=%s, output_email_path=%s, output_compare_path=%s",
        result.get("output_resume_path"),
        result.get("output_email_path"),
        result.get("output_compare_path"),
    )
    return result


if __name__ == "__main__":
    from src.lib.config import setup_logging
    setup_logging()
    do_send_email = "email" in sys.argv
    run_workflow(send_email_flag=do_send_email)
