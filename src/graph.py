"""LangGraph workflow: load inputs -> load resume content -> refine experience/projects -> generate email -> write outputs.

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
  ┌───────────────┐     ┌─────────────────┐     ┌───────────────┐     ┌─────┐
  │ refine_resume │ ───►│ generate_email  │ ───►│ write_outputs │ ───►│ END │
  └───────────────┘     └─────────────────┘     └───────────────┘     └─────┘
"""

import logging

from langgraph.graph import END, StateGraph

from src.nodes import (
    generate_email,
    load_inputs,
    load_resume_content,
    refine_resume,
    write_outputs,
)
from src.states import WorkflowState

logger = logging.getLogger(__name__)


def _has_errors(state: WorkflowState) -> str:
    """Route to 'end' if there are errors, else continue."""
    return "end" if (state.get("errors")) else "continue"


def build_graph():
    """Build and compile the resume refinement + email generation graph."""
    logger.info("Building workflow graph")
    graph = StateGraph(WorkflowState)

    graph.add_node("load_inputs", load_inputs)
    graph.add_node("load_resume_content", load_resume_content)
    graph.add_node("refine_resume", refine_resume)
    graph.add_node("generate_email", generate_email)
    graph.add_node("write_outputs", write_outputs)

    graph.set_entry_point("load_inputs")
    graph.add_conditional_edges("load_inputs", _has_errors, {"continue": "load_resume_content", "end": END})
    graph.add_conditional_edges("load_resume_content", _has_errors, {"continue": "refine_resume", "end": END})
    graph.add_edge("refine_resume", "generate_email")
    graph.add_edge("generate_email", "write_outputs")
    graph.add_edge("write_outputs", END)

    return graph.compile()


def run_workflow() -> dict:
    """Run the workflow and return final state."""
    app = build_graph()
    logger.info("Starting workflow execution")
    initial: WorkflowState = {}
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
    run_workflow()
