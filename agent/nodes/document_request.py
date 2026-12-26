"""
Document request node.

Asks the citizen which document type they need, then calls the
government API to initiate preparation. Detects document type
from conversation context when possible.
"""

import httpx
from langchain_core.messages import AIMessage, HumanMessage

from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import mark_completed, get_honorific, api_base, trusted_headers

logger = get_logger(__name__)

API_BASE = api_base()

DOCUMENT_TYPES = {
    "birth_certificate": {
        "hi": "जन्म प्रमाण पत्र",
        "en": "birth certificate",
        "keywords_hi": ["जन्म", "जन्म प्रमाण पत्र", "janm"],
        "keywords_en": ["birth", "birth certificate"],
    },
    "residence_cert": {
        "hi": "निवास प्रमाण पत्र",
        "en": "residence certificate",
        "keywords_hi": ["निवास", "पता प्रमाण"],
        "keywords_en": ["residence", "address"],
    },
    "marriage_cert": {
        "hi": "विवाह प्रमाण पत्र",
        "en": "marriage certificate",
        "keywords_hi": ["विवाह", "शादी प्रमाण पत्र"],
        "keywords_en": ["marriage"],
    },
    "criminal_record": {
        "hi": "चरित्र प्रमाण पत्र",
        "en": "criminal record",
        "keywords_hi": ["चरित्र प्रमाण पत्र", "पुलिस सत्यापन"],
        "keywords_en": ["criminal", "criminal record", "police verification"],
    },
}


def _normalize(text: str) -> str:
    """Normalize text for matching."""
    return text.lower()


def _detect_document_type(messages: list, language: str) -> str | None:
    """Try to detect document type from conversation history."""
    # Check last 4 messages for document type keywords
    for msg in reversed(messages[-4:]):
        if not isinstance(msg, HumanMessage) and getattr(msg, "type", "") != "human":
            continue
        normalized = _normalize(msg.content)
        for doc_type, info in DOCUMENT_TYPES.items():
            # Both keyword sets, as in appointment_book: a Hindi
            # speaker may say "birth certificate" in English.
            for keyword in info["keywords_hi"] + info["keywords_en"]:
                if _normalize(keyword) in normalized:
                    return doc_type
    return None


def _request_via_api(citizen_id: int, document_type: str) -> dict | None:
    """Call government API to request document."""
    try:
        payload = {
            "citizen_id": citizen_id,
            "document_type": document_type,
        }
        r = httpx.post(f"{API_BASE}/documents/request", json=payload, headers=trusted_headers(), timeout=5.0)
        if r.status_code == 200:
            return r.json()
        logger.warning(f"Document API returned {r.status_code}: {r.text}")
        return None
    except httpx.RequestError as e:
        logger.error(f"Document API unreachable: {e}")
        return None


def document_request(state: AgentState) -> dict:
    """Initiate a document request via government API."""
    profile = state.get("citizen_profile")
    language = state.get("language", "en")
    messages = state.get("messages", [])

    if not profile or not profile.get("citizen_id"):
        # A profile without citizen_id cannot request: ask for
        # verification instead of calling the API with None.
        msg = ("I need to verify your identity before processing a document request."
               if language == "en" else
               "दस्तावेज़ के अनुरोध से पहले मुझे आपकी पहचान की पुष्टि करनी होगी।")
        return {
            "messages": [AIMessage(content=msg)],
            "completed_intents": mark_completed(state, "document_request"),
            "service_node_name": "document_request",
            "api_calls_count": 0,
        }

    first_name = get_honorific(profile, language)
    citizen_id = profile.get("citizen_id")

    # Try to detect document type from conversation
    doc_type = _detect_document_type(messages, language)

    if not doc_type:
        # Ask which document type
        if language == "en":
            msg = (f"{first_name}, which type of document would you like to request? "
                   f"I can help with birth certificate, residence certificate, "
                   f"marriage certificate, or criminal record.")
        else:
            msg = (f"{first_name}, आप कौन सा दस्तावेज़ माँगना चाहते हैं? "
                   f"जन्म प्रमाण पत्र, निवास प्रमाण पत्र, विवाह प्रमाण पत्र "
                   f"या चरित्र प्रमाण पत्र में मैं आपकी मदद कर सकता हूँ।")
        return {"messages": [AIMessage(content=msg)], "service_node_name": "document_request", "api_calls_count": 0}

    # Call government API with detected type
    result = _request_via_api(citizen_id, doc_type)
    doc_name = DOCUMENT_TYPES[doc_type]["hi" if language == "hi" else "en"]

    if result:
        ref = result.get("request_ref", "")
        days = result.get("estimated_days", 5)

        if language == "en":
            msg = (f"{first_name}, your {doc_name} request has been submitted. "
                   f"Reference number: {ref}. "
                   f"Estimated preparation time: {days} business days. "
                   f"You can check the status anytime by asking me.")
        else:
            msg = (f"{first_name}, आपके {doc_name} का अनुरोध दर्ज हो गया है। "
                   f"संदर्भ संख्या: {ref}। "
                   f"अनुमानित समय: {days} कार्य दिवस। "
                   f"आप कभी भी मुझसे इसकी स्थिति पूछ सकते हैं।")
    else:
        if language == "en":
            msg = (f"{first_name}, I wasn't able to process your {doc_name} request right now. "
                   f"Please try again later or please try again after some time.")
        else:
            msg = (f"{first_name}, मैं अभी आपके {doc_name} का अनुरोध पूरा नहीं कर पाया। "
                   f"कृपया कुछ समय बाद फिर कोशिश करें।")

    logger.info(f"Document request | citizen_id={citizen_id} | type={doc_type} | success={bool(result)}")

    return {
        "messages": [AIMessage(content=msg)],
        "completed_intents": mark_completed(state, "document_request"),
        "service_node_name": "document_request",
        "api_calls_count": 1,
    }
