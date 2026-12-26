"""
Document request status node.

Calls the government API to list all document requests for a citizen.
"""

import httpx
from langchain_core.messages import AIMessage

from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import mark_completed, get_honorific, api_base, trusted_headers

logger = get_logger(__name__)

API_BASE = api_base()


def _fetch_document_requests(citizen_id: int) -> list[dict]:
    """Call government API for citizen's document requests."""
    try:
        r = httpx.get(f"{API_BASE}/documents/{citizen_id}", headers=trusted_headers(), timeout=5.0)
        if r.status_code == 200:
            return r.json()
        return []
    except httpx.RequestError as e:
        logger.error(f"Documents API unreachable: {e}")
        return []


def document_status(state: AgentState) -> dict:
    """List all document requests for the authenticated citizen."""
    profile = state.get("citizen_profile")
    language = state.get("language", "en")

    if not profile:
        msg = ("I need to verify your identity before checking document requests."
               if language == "en" else
               "दस्तावेज़ अनुरोध देखने से पहले मुझे आपकी पहचान की पुष्टि करनी होगी।")
        return {
            "messages": [AIMessage(content=msg)],
            "completed_intents": mark_completed(state, "document_status"),
            "service_node_name": "document_status",
            "api_calls_count": 0,
        }

    citizen_id = profile.get("citizen_id")
    first_name = get_honorific(profile, language)

    docs = _fetch_document_requests(citizen_id) if citizen_id else []

    if not docs:
        msg = (f"{first_name}, you have no document requests on record."
               if language == "en" else
               f"{first_name}, आपका कोई दस्तावेज़ अनुरोध दर्ज नहीं है।")
    elif len(docs) == 1:
        d = docs[0]
        if language == "en":
            msg = (f"{first_name}, your {d['document_type']} request ({d['request_ref']}) "
                   f"is {d['status']}. Estimated: {d['estimated_days']} business days.")
        else:
            msg = (f"{first_name}, आपका {d['document_type']} अनुरोध ({d['request_ref']}) "
                   f"स्थिति {d['status']} है। अनुमानित समय: {d['estimated_days']} कार्य दिवस।")
    else:
        if language == "en":
            msg = f"{first_name}, you have {len(docs)} document requests. "
            for d in docs:
                msg += f"{d['document_type']} ({d['request_ref']}): {d['status']}। "
        else:
            msg = f"{first_name}, आपके {len(docs)} दस्तावेज़ अनुरोध हैं। "
            for d in docs:
                msg += f"{d['document_type']} ({d['request_ref']}): {d['status']}। "

    logger.info(f"Document status | citizen={first_name} | count={len(docs)}")

    return {
        "messages": [AIMessage(content=msg)],
        "completed_intents": mark_completed(state, "document_status"),
        "service_node_name": "document_status",
        "api_calls_count": 1 if citizen_id else 0,
    }
