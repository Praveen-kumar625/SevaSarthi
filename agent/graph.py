"""
LangGraph agent workflow for citizen services.

Graph structure:
  START → intent_classify → [service node chosen by intent] → END

The ElevenLabs workflow_node ([NODE:xxx] marker) is kept in state for
analytics but does not choose the node: intent_classify always decides,
so a topic change is handled even if the workflow is stuck on one node.
There is no service_router step — its reply would be discarded, since
the server speaks only the last message (see agent/nodes/service_router.py).
"""

from dotenv import load_dotenv
load_dotenv()

from langgraph.graph import END, START, StateGraph

from agent.state import AgentState
from agent.nodes.intent_classify import intent_classify
from agent.nodes.status_check import status_check
from agent.nodes.appointment_book import appointment_book
from agent.nodes.document_request import document_request
from agent.nodes.faq_answer import faq_answer
from agent.nodes.complaint import complaint
from agent.nodes.escalate import escalate
from agent.nodes.appointment_list import appointment_list
from agent.nodes.appointment_cancel import appointment_cancel
from agent.nodes.document_status import document_status


# --- Valid workflow node names (from ElevenLabs [NODE:xxx] markers) ---
WORKFLOW_NODES = {
    "service_router",
    "status_check",
    "appointment_book",
    "appointment_list",
    "appointment_cancel",
    "document_request",
    "document_status",
    "faq_answer",
    "complaint",
    "escalate",
}


def entry_router(state: AgentState) -> str:
    """Always classify intent first, whatever workflow_node says.

    workflow_node is deliberately not honoured as a direct route: the
    ElevenLabs workflow can be stuck on one node while the citizen has
    changed topic, and classification from conversation history is what
    catches that. Making workflow_node authoritative is a design
    decision for Praveen, not a silent change here.
    """
    return "intent_classify"


def route_by_intent(state: AgentState) -> str:
    """Conditional edge after intent_classify: service node by intent."""
    intent = state.get("current_intent", "unknown")

    routing = {
        "status_check": "status_check",
        "appointment_book": "appointment_book",
        "appointment_list": "appointment_list",
        "appointment_cancel": "appointment_cancel",
        "document_request": "document_request",
        "document_status": "document_status",
        "faq": "faq_answer",
        "fee_inquiry": "faq_answer",
        "complaint": "complaint",
        "escalate": "escalate",
        "unknown": "faq_answer",
    }

    return routing.get(intent, "faq_answer")


def build_graph(checkpointer=None):
    """Build and return the compiled LangGraph agent.

    Args:
        checkpointer: Optional checkpointer for state persistence.
                      Pass MemorySaver() for demo, PostgresSaver for production.
    """
    builder = StateGraph(AgentState)

    # --- Add nodes ---
    builder.add_node("intent_classify", intent_classify)
    builder.add_node("status_check", status_check)
    builder.add_node("appointment_book", appointment_book)
    builder.add_node("document_request", document_request)
    builder.add_node("faq_answer", faq_answer)
    builder.add_node("complaint", complaint)
    builder.add_node("escalate", escalate)
    builder.add_node("appointment_list", appointment_list)
    builder.add_node("appointment_cancel", appointment_cancel)
    builder.add_node("document_status", document_status)

    # --- Entry: always intent classify, then straight to the service node ---
    builder.add_conditional_edges(START, entry_router)
    builder.add_conditional_edges("intent_classify", route_by_intent)

    # --- All service nodes end after completing ---
    for node in ["status_check", "appointment_book", "appointment_list",
                 "appointment_cancel", "document_request", "document_status",
                 "faq_answer", "complaint", "escalate"]:
        builder.add_edge(node, END)

    return builder.compile(checkpointer=checkpointer)


# Default graph without checkpointer (for testing / direct invocation)
graph = build_graph()
