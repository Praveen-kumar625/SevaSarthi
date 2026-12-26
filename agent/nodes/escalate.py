"""
Escalation node.

Generates an empathetic transfer message based on conversation context.
Uses LLM to adapt tone — frustrated caller gets acknowledgment,
normal request gets standard transfer message.

Also generates a context summary for the human operator and logs
the handoff event via /handoff endpoint.

In production with Twilio (ENABLE_PHONE_TRANSFER=true), also returns
a transfer_to_number system tool call with operator context.
"""

import json
import os
import uuid

import httpx
from langchain_core.messages import AIMessage, SystemMessage, HumanMessage

from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import get_llm, mark_completed, get_honorific, api_base

logger = get_logger(__name__)

API_BASE = api_base()
_TRANSFER_NUMBER = os.getenv("OPERATOR_TRANSFER_NUMBER", "").strip()
_ENABLE_TRANSFER = os.getenv("ENABLE_PHONE_TRANSFER", "false").lower() == "true"

ESCALATE_PROMPT = """You are a government citizen services assistant named SevaSarthi.
The caller needs to be transferred to a human operator.

Based on the caller's last message, generate a SHORT (1-2 sentences) transfer message.
Your response will be read aloud by text-to-speech.

Rules:
- If the caller is frustrated or angry: acknowledge their frustration first, then transfer
  Example: "Aapki pareshani samajh sakta hoon, maaf kijiye. Main aapko abhi ek adhikari se jodta hoon."
- If the caller simply requested an operator: standard polite transfer
  Example: "Main aapko ek adhikari se jod raha hoon, kripya ek pal rukiye."
- Never use formatting, bullet points, or numbers
- Respond in {language_name}
- Keep it warm and human — this person is about to talk to a real person"""

SUMMARY_PROMPT = """Summarize this conversation for a human operator in 2-3 sentences.
Include: what the citizen wanted, what was done, why they're being transferred.
If the citizen is authenticated, mention their name.
Write in {language_name}. Be concise and factual."""


def _generate_operator_summary(messages: list, language: str) -> str:
    """Generate conversation summary for the human operator."""
    language_name = "Hindi" if language == "hi" else "Indian English"
    conv_messages = [m for m in messages if not isinstance(m, SystemMessage)]

    try:
        response = get_llm(temperature=0.3).invoke([
            SystemMessage(content=SUMMARY_PROMPT.format(language_name=language_name)),
            *conv_messages[-10:],  # Last 10 messages for context
        ])
        return response.content
    except Exception as e:
        logger.warning(f"Could not generate operator summary: {e}")
        return "नागरिक अधिकारी से बात करना चाहते हैं।" if language == "hi" else "Citizen requesting officer assistance."


def _log_handoff(session_id: str, reason: str, summary: str, language: str,
                 current_intent: str = "", completed_intents: list | None = None,
                 authenticated: bool = False) -> bool:
    """Log handoff event via API, with the operator summary packet.

    The summary used to be generated and then dropped here, so the
    operator packet never left this process. It now travels in the
    request body; the API records only its length (no raw citizen
    summary in the audit DB or logs). Cycle 19 completes the
    packet with structured context an operator needs first — what
    the citizen was doing (current_intent), what already finished
    (completed_intents), and whether identity was verified
    (authenticated, a flag only: no citizen_id in the packet).
    Returns whether the API accepted the packet; a silent drop
    used to look exactly like success.
    """
    try:
        response = httpx.post(f"{API_BASE}/handoff", json={
            "session_id": session_id or f"escalate-{uuid.uuid4().hex[:12]}",
            "reason": reason,
            "language": language,
            "summary": summary,
            "current_intent": current_intent,
            "completed_intents": list(completed_intents or []),
            "authenticated": authenticated,
        }, timeout=3.0)
        if response.status_code != 200:
            logger.warning(
                f"Handoff packet rejected | status={response.status_code}")
            return False
        return True
    except Exception as e:
        logger.warning(f"Could not log handoff: {type(e).__name__}")
        return False


def _detect_escalation_reason(messages: list) -> str:
    """Detect why the caller is being escalated from conversation context."""
    if not messages:
        return "caller_request"

    last_user_msg = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage) or getattr(msg, "type", "") == "human":
            last_user_msg = msg.content.lower()
            break

    # Check for frustration indicators
    frustration_words = ["gussa", "pareshan", "bakwaas", "bekar", "shikayat",
                         "angry", "frustrated", "ridiculous", "terrible"]
    if any(w in last_user_msg for w in frustration_words):
        return "frustration"

    return "caller_request"


def escalate(state: AgentState) -> dict:
    """Escalate to human operator with context summary and empathetic message."""
    language = state.get("language", "en")
    messages = state.get("messages", [])
    profile = state.get("citizen_profile")
    language_name = "Hindi" if language == "hi" else "Indian English"

    # Get last user message for tone
    user_msg = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage) or getattr(msg, "type", "") == "human":
            user_msg = msg.content
            break

    # Generate empathetic transfer message for caller. An LLM outage
    # must not crash the turn of a citizen already asking for a human:
    # fall back to a plain deterministic message. When no phone
    # transfer is configured the fallback does not promise one.
    try:
        response = get_llm(temperature=0.3).invoke([
            SystemMessage(content=ESCALATE_PROMPT.format(language_name=language_name)),
            HumanMessage(content=user_msg or "I want to speak to an officer"),
        ])
        client_message = response.content if isinstance(response.content, str) else ""
    except Exception as e:
        logger.warning(f"Escalate LLM failed, fallback message: {type(e).__name__}")
        client_message = ""
    if not client_message.strip():
        if _ENABLE_TRANSFER and _TRANSFER_NUMBER:
            client_message = (
                "माफ़ कीजिए। मैं आपको अभी एक अधिकारी से जोड़ रहा हूँ, कृपया एक पल रुकिए।"
                if language == "hi" else
                "I am sorry for the trouble. I am connecting you to an officer now, please hold for a moment."
            )
        else:
            client_message = (
                "माफ़ कीजिए। अधिकारी से बात करने का आपका अनुरोध नोट कर लिया गया है। "
                "इस डेमो से सीधे कॉल नहीं जोड़ी जा सकती, कृपया आधिकारिक हेल्पलाइन या कार्यालय से संपर्क करें।"
                if language == "hi" else
                "I am sorry for the trouble. Your request to speak to an officer has been noted. "
                "This demo cannot connect a call directly, so please contact the official helpline or office."
            )

    # Generate context summary for operator
    operator_summary = _generate_operator_summary(messages, language)

    # Detect escalation reason
    reason = _detect_escalation_reason(messages)

    # Add citizen info to summary if authenticated
    if profile:
        honorific = get_honorific(profile, language)
        citizen_id = profile.get("citizen_id", "")
        operator_summary = f"Citizen: {honorific} (ID: {citizen_id}). {operator_summary}" if language == "en" else f"नागरिक: {honorific} (ID: {citizen_id})। {operator_summary}"

    # Log handoff. Session id is a fresh random id — it used to be
    # the first 20 characters of the citizen's first message, which
    # put raw citizen text into the audit DB as an identifier.
    _log_handoff(
        session_id=f"escalate-{uuid.uuid4().hex[:12]}",
        reason=reason,
        summary=operator_summary,
        language=language,
        current_intent=state.get("current_intent", "") or "",
        completed_intents=state.get("completed_intents", []),
        authenticated=bool(profile),
    )

    logger.info(f"Escalation | reason={reason} | transfer_enabled={_ENABLE_TRANSFER} | summary_len={len(operator_summary)}")

    if _ENABLE_TRANSFER and _TRANSFER_NUMBER:
        tool_call = {
            "id": f"call_{uuid.uuid4().hex[:12]}",
            "type": "function",
            "function": {
                "name": "transfer_to_number",
                "arguments": json.dumps({
                    "reason": reason,
                    "transfer_number": _TRANSFER_NUMBER,
                    "client_message": client_message,
                    "agent_message": operator_summary,
                }),
            },
        }
        msg = AIMessage(
            content=client_message,
            additional_kwargs={"tool_calls": [tool_call]},
        )
    else:
        msg = AIMessage(content=client_message)

    return {
        "messages": [msg],
        "completed_intents": mark_completed(state, "escalate"),
        "service_node_name": "escalate",
        "api_calls_count": 1,  # handoff log
    }
