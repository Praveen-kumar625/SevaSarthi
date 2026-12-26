"""
Service router node — NOT wired into agent/graph.py.

The server speaks only the graph's last message, so running this
before a service node would discard its reply (one wasted LLM call
per turn) and leave an unheard assistant message in the history the
service node reads. Kept only for a future workflow-only turn where
this node is the final one and its reply is actually spoken.
"""

from langchain_core.messages import SystemMessage

from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import get_llm

logger = get_logger(__name__)

ROUTER_PROMPT = """You are SevaSarthi, a government citizen services voice assistant.
The citizen has been authenticated. Respond naturally to their request.
Your response will be READ ALOUD — keep it short, natural, no formatting.

If the citizen has already stated what they need (in conversation history),
acknowledge it and say you're helping with that.
If not, ask how you can help them.

Respond in {language_name}."""


def service_router(state: AgentState) -> dict:
    """Respond to user's request using conversation context."""
    messages = state.get("messages", [])
    language = state.get("language", "en")
    language_name = "Hindi" if language == "hi" else "Indian English"

    conv_messages = [m for m in messages if not isinstance(m, SystemMessage)]

    response = get_llm(temperature=0.7).invoke([
        SystemMessage(content=ROUTER_PROMPT.format(language_name=language_name)),
        *conv_messages,
    ])

    logger.info(f"Service router | response generated from conversation context")

    return {"messages": [response]}
