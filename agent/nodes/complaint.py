"""
Complaint recording node.

Slot-filling (cycle 19): a complaint packet needs two slots —
what happened (description) and which service/office it is about
(category). A bare "complaint karni hai" used to be marked noted
and completed with neither slot filled. Now a deterministic
Hindi/English question asks for the missing slot(s) once, without
marking the intent completed, so the citizen's next turn can fill
them. If the question was already asked, the next reply is
accepted as-is: this demo cannot file an official complaint
anyway, so interrogating the citizen in a loop helps nobody.

Detection is keyword/word-count only (no LLM): it decides whether
to ask, never what the complaint says. The citizen's words are
not echoed back, stored, or logged here.
"""

import re

from langchain_core.messages import AIMessage, HumanMessage

from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import mark_completed

logger = get_logger(__name__)

# Marker phrases of our own missing-slot question, used to ask
# only once (history-derived, like appointment slot offering).
_ASKED_MARKERS = ("what happened, and which service or office",
                  "क्या हुआ, और यह किस सेवा या कार्यालय")

# Words that carry no complaint detail on their own.
_GENERIC = {
    "complaint", "shikayat", "शिकायत", "file", "karni", "karna",
    "hai", "hain", "mujhe", "meri", "mera", "please", "kripya",
    "कृपया", "want", "wants", "register", "lodge", "raise",
    "about", "against", "regarding", "the", "this", "that",
    "with", "from", "have", "been", "very", "really", "just",
    "करनी", "करना", "है", "मुझे", "मेरी", "मेरा", "बारे", "में",
}

# Service/office category keywords (English, Hindi, Hinglish).
_CATEGORY_KEYWORDS = (
    "passport", "पासपोर्ट", "aadhaar", "aadhar", "आधार", "id card",
    "license", "licence", "लाइसेंस", "birth", "जन्म", "residence",
    "निवास", "marriage", "विवाह", "certificate", "प्रमाण पत्र",
    "document", "दस्तावेज़", "दस्तावेज", "appointment", "अपॉइंटमेंट",
    "application", "आवेदन", "status", "स्थिति", "office", "कार्यालय",
    "karyalaya", "staff", "कर्मचारी", "karmchari", "officer",
    "अधिकारी", "adhikari", "fee", "fees", "शुल्क", "shulk",
    "payment", "भुगतान", "portal", "website", "service", "seva",
    "सेवा", "process", "prakriya", "प्रक्रिया",
)

# Problem words: two meaningful words including one of these is
# already a description ("unhappy with the process").
_PROBLEM_WORDS = {
    "terrible", "unhappy", "angry", "frustrated", "rude", "delay",
    "delayed", "waiting", "waited", "wait", "problem", "dikkat",
    "दिक्कत", "pareshan", "परेशान", "badtameezi", "बदतमीज़ी",
    "galat", "गलत", "wrong", "error", "failed", "failure",
    "rejected", "pending", "slow", "bad", "bekar", "बेकार",
    "bakwaas", "बकवास", "gussa", "गुस्सा", "hours", "ghante",
    "घंटे", "days", "din", "दिन",
}


def _human_texts(messages: list) -> list[str]:
    return [
        m.content for m in messages
        if (isinstance(m, HumanMessage) or getattr(m, "type", "") == "human")
        and isinstance(getattr(m, "content", None), str)
    ]


def _missing_slots(messages: list) -> tuple[bool, bool]:
    """Return (description_missing, category_missing).

    Looks at the last three citizen messages together, so a reply
    to our question fills slots named in the first message.
    """
    text = " ".join(_human_texts(messages)[-3:]).lower()
    category_missing = not any(kw in text for kw in _CATEGORY_KEYWORDS)
    tokens = [t for t in re.findall(r"[^\W\d_]+", text, re.UNICODE)
              if len(t) >= 3 and t not in _GENERIC]
    description_missing = not (
        len(tokens) >= 3
        or (len(tokens) >= 2 and any(t in _PROBLEM_WORDS for t in tokens))
    )
    return description_missing, category_missing


def _already_asked(messages: list) -> bool:
    for m in messages:
        if isinstance(m, AIMessage) or getattr(m, "type", "") == "ai":
            content = getattr(m, "content", "")
            if isinstance(content, str) and any(
                    marker in content.lower() for marker in _ASKED_MARKERS):
                return True
    return False


def complaint(state: AgentState) -> dict:
    """Ask for missing complaint slots once, else note honestly."""
    language = state.get("language", "en")
    messages = state.get("messages", [])

    description_missing, category_missing = _missing_slots(messages)
    if (description_missing or category_missing) and not _already_asked(messages):
        if language == "en":
            # Honest limit first, before collecting details: the
            # citizen should not describe a problem expecting an
            # official filing this demo cannot make.
            msg = ("This demo cannot file an official complaint or give "
                   "a reference number, but I can note it here. Please "
                   "tell me: what happened, and which service or office "
                   "is it about?")
        else:
            msg = ("यह डेमो आधिकारिक शिकायत दर्ज नहीं कर सकता और संदर्भ "
                   "संख्या भी नहीं दे सकता, लेकिन मैं इसे यहाँ नोट कर "
                   "सकता हूँ। कृपया बताइए: क्या हुआ, और यह किस सेवा या "
                   "कार्यालय के बारे में है?")
        logger.info(
            "Complaint missing slots | description_missing=%s | "
            "category_missing=%s", description_missing, category_missing)
        # Not completed: the citizen's next turn fills the slots.
        return {
            "messages": [AIMessage(content=msg)],
            "service_node_name": "complaint",
            "api_calls_count": 0,
        }

    if language == "en":
        msg = ("I have noted your complaint in this demo. This demo cannot file an official complaint or give a reference number. "
               "Please also register it on the official government portal or office so it reaches the right authority. "
               "Is there anything else I can help you with?")
    else:
        msg = ("मैंने आपकी शिकायत इस डेमो में नोट कर ली है। यह डेमो आधिकारिक शिकायत दर्ज नहीं कर सकता और संदर्भ संख्या भी नहीं दे सकता। "
               "कृपया इसे आधिकारिक सरकारी पोर्टल या कार्यालय में भी दर्ज करें ताकि यह सही अधिकारी तक पहुँचे। "
               "क्या मैं आपकी किसी और काम में मदद कर सकता हूँ?")

    logger.info("Complaint noted in demo session (no official filing)")

    return {
        "messages": [AIMessage(content=msg)],
        "completed_intents": mark_completed(state, "complaint"),
        "service_node_name": "complaint",
        "api_calls_count": 0,
    }
