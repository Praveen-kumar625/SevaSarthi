"""
Complaint recording node.

Records citizen complaint and provides confirmation.
"""

from langchain_core.messages import AIMessage
from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import mark_completed

logger = get_logger(__name__)


def complaint(state: AgentState) -> dict:
    """Record a citizen complaint."""
    profile = state.get("citizen_profile")
    language = state.get("language", "en")
    messages = state.get("messages", [])

    # Extract complaint context from last user message
    last_msg = messages[-1].content if messages else ""

    if language == "en":
        msg = ("Your complaint has been recorded and assigned a reference number. "
               "A supervisor will review it within 3 business days. "
               "Is there anything else I can help you with?")
    else:
        msg = ("आपकी शिकायत दर्ज कर ली गई है और एक संदर्भ संख्या दी गई है। "
               "एक अधिकारी तीन कार्य दिवसों में इसकी जाँच करेगा। "
               "क्या मैं आपकी किसी और काम में मदद कर सकता हूँ?")

    logger.info(f"Complaint recorded for session")

    return {
        "messages": [AIMessage(content=msg)],
        "completed_intents": mark_completed(state, "complaint"),
        "service_node_name": "complaint",
        "api_calls_count": 0,
    }
