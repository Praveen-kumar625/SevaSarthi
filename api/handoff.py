"""
Human handoff and guest mode endpoints.

POST /handoff — logs transfer event, returns handoff confirmation
GET  /guest/info — limited FAQ access without authentication

Primary language: English (Indian English). Hindi (hi) is the
secondary Indian language.
"""

# Author: Praveen Kumar Jayswal

from datetime import UTC, datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from agent.logging_config import get_logger
from api.models import AuthAuditLog, get_db

logger = get_logger(__name__)

router = APIRouter(tags=["handoff"])


# --- Request / Response models ---

class HandoffRequest(BaseModel):
    """Request to transfer caller to human operator."""
    session_id: str
    reason: str  # "auth_failure", "caller_request", "out_of_scope", "frustration"
    auth_attempts: int = 0
    language: str = "en"
    # Operator summary packet from the escalate node. Accepted so the
    # packet is not silently dropped; only its length is logged or
    # stored, never the raw citizen summary.
    summary: str = ""
    # Structured operator context (cycle 19): what the citizen was
    # doing, what already finished, whether identity was verified.
    # Defaults keep older callers valid. No citizen_id here.
    current_intent: str = ""
    completed_intents: list[str] = []
    authenticated: bool = False


class HandoffResponse(BaseModel):
    """Handoff confirmation."""
    transferred: bool
    message: str
    queue_position: int | None = None


class GuestInfoRequest(BaseModel):
    """Guest mode query — no auth required."""
    question: str
    language: str = "en"


class GuestInfoResponse(BaseModel):
    """Guest mode response — limited to general info."""
    answer: str
    source: str
    requires_auth: bool = False


# --- Handoff reasons for analytics ---

HANDOFF_REASONS = {
    "auth_failure": "Identity verification failed (3 attempts)",
    "caller_request": "Caller requested to speak to an operator",
    "out_of_scope": "Request out of scope",
    "frustration": "Caller frustration detected",
}

# Author: Praveen Kumar Jayswal — Guest mode FAQ in Hindi (hi) and Indian English (en)
# Offices reference Indian citizen service channels such as UMANG and DigiLocker.
GUEST_FAQ = {
    "hi": [
        {
            "keywords": ["काम", "घंटे", "समय", "khula", "open", "kaam ke ghante", "samay", "kab khulta"],
            "answer": "नागरिक सेवाएं इस डेमो में सोमवार से शुक्रवार, सुबह 9:00 से शाम 5:00 तक उपलब्ध हैं। यह समय सत्यापित नहीं है; कृपया संबंधित कार्यालय या आधिकारिक पोर्टल से पुष्टि करें।",
            "source": "सामान्य जानकारी",
        },
        {
            "keywords": ["पता", "कहां", "स्थान", "निकटतम", "pata", "kahan", "nazdeek"],
            "answer": "निकटतम नागरिक सेवा कार्यालय के लिए UMANG ऐप या DigiLocker देखें, या नागरिक हेल्पलाइन पर कॉल करें।",
            "source": "सामान्य जानकारी",
        },
        {
            "keywords": ["दस्तावेज", "जरूरी", "एविडेंस", "कागज", "dastavej", "kagaz", "document chahiye"],
            "answer": "आवश्यक दस्तावेज: पहचान पत्र की प्रति, पते का प्रमाण और 2 पासपोर्ट साइज फोटो। विस्तृत जानकारी के लिए पहचान सत्यापन जरूरी है।",
            "source": "सामान्य जानकारी",
        },
        {
            "keywords": ["शुल्क", "कीमत", "भुगतान", "खर्च", "shulk", "keemat", "kharch", "paisa kitna", "fees", "fee"],
            "answer": "प्रोसेसिंग शुल्क सेवा के प्रकार के अनुसार अलग-अलग होता है। विस्तृत शुल्क जानकारी के लिए अपनी पहचान सत्यापित करें या UMANG पोर्टल देखें।",
            "source": "सामान्य जानकारी",
        },
        {
            "keywords": ["अपॉइंटमेंट", "बुक", "समय तय", "appointment", "book karna"],
            "answer": "अपॉइंटमेंट बुक करने के लिए पहचान सत्यापन जरूरी है। सत्यापन के बाद हम आपके लिए उपयुक्त तारीख और समय तय कर सकते हैं।",
            "source": "सामान्य जानकारी",
            "requires_auth": True,
        },
        {
            "keywords": ["आवेदन", "स्थिति", "जांच", "avedan", "stithi", "status kya"],
            "answer": "आवेदन की स्थिति देखने के लिए पहचान सत्यापन जरूरी है। आप अपने आधार नंबर या आवेदन संदर्भ संख्या से सत्यापन करा सकते हैं।",
            "source": "सामान्य जानकारी",
            "requires_auth": True,
        },
    ],
    "en": [
        {
            "keywords": ["hours", "open", "working"],
            "answer": "Citizen Services operates Monday to Friday, 09:00-17:00 in this demo. This timing is unverified; please confirm with the concerned office or official portal.",
            "source": "General Info",
        },
        {
            "keywords": ["address", "location", "where"],
            "answer": "For the nearest citizen services office, please check the UMANG app or DigiLocker, or call the citizen helpline.",
            "source": "General Info",
        },
        {
            "keywords": ["document", "required", "need"],
            "answer": "Required documents: ID card copy, proof of address, and 2 passport photos. For detailed information, identity verification is required.",
            "source": "General Info",
        },
        {
            "keywords": ["fee", "cost", "price", "charge"],
            "answer": "Processing fees vary by service type. For detailed fee information, please verify your identity or check the UMANG portal.",
            "source": "General Info",
        },
        {
            "keywords": ["appointment", "book", "schedule"],
            "answer": "Booking an appointment requires identity verification. Once verified, we can find a suitable date and time for you.",
            "source": "General Info",
            "requires_auth": True,
        },
        {
            "keywords": ["application", "status", "check"],
            "answer": "Checking application status requires identity verification. You can verify using your Aadhaar number or application reference number.",
            "source": "General Info",
            "requires_auth": True,
        },
    ],
}


# Author: Praveen Kumar Jayswal — keyword FAQ lookup (Hindi + Indian English)
def _find_faq_answer(question: str, language: str) -> GuestInfoResponse | None:
    """Simple keyword matching for guest FAQ."""
    question_lower = question.lower()
    faqs = GUEST_FAQ.get(language, GUEST_FAQ["en"])

    for faq in faqs:
        if any(kw in question_lower for kw in faq["keywords"]):
            return GuestInfoResponse(
                answer=faq["answer"],
                source=faq.get("source", "सामान्य जानकारी"),
                requires_auth=faq.get("requires_auth", False),
            )

    return None


# --- Endpoints ---

# Author: Praveen Kumar Jayswal — human operator handoff endpoint
@router.post("/handoff", response_model=HandoffResponse)
def request_handoff(
    request: HandoffRequest,
    db: Session = Depends(get_db),
):
    """Transfer caller to human operator."""
    reason_text = HANDOFF_REASONS.get(request.reason, request.reason)
    logger.info(
        f"Handoff requested | session={request.session_id} | "
        f"reason={request.reason} | summary_len={len(request.summary)} | "
        f"intent={request.current_intent or '-'} | "
        f"completed={','.join(request.completed_intents) or '-'} | "
        f"authenticated={request.authenticated}"
    )

    # Log handoff event in audit trail
    audit = AuthAuditLog(
        timestamp=datetime.now(UTC),
        session_id=request.session_id,
        method="handoff",
        attempt_number=request.auth_attempts,
        result="transferred",
        failure_reason=request.reason,
    )
    db.add(audit)
    db.commit()

    # No operator queue exists behind this demo endpoint, so there
    # is no queue position to report and no transfer has happened:
    # say exactly that instead of inventing position 3 (the audit
    # row above still records the escalation event for analytics).
    if request.language == "en":
        message = (
            f"Your request to speak to a human operator has been recorded. "
            f"Reason: {reason_text}. This demo cannot connect you to an "
            f"operator or give a queue position; please contact the "
            f"official helpline or office."
        )
    else:
        message = (
            f"मानव ऑपरेटर से बात करने का आपका अनुरोध नोट कर लिया गया है। "
            f"कारण: {reason_text}। यह डेमो आपको ऑपरेटर से नहीं जोड़ सकता "
            f"और कतार की स्थिति नहीं दे सकता; कृपया आधिकारिक हेल्पलाइन "
            f"या कार्यालय से संपर्क करें।"
        )

    return HandoffResponse(
        transferred=False,
        message=message,
        queue_position=None,
    )


# Author: Praveen Kumar Jayswal — guest info endpoint (no auth, Hindi + English)
@router.post("/guest/info", response_model=GuestInfoResponse)
def guest_info(request: GuestInfoRequest):
    """Answer general questions without authentication."""
    logger.info(f"Guest query | language={request.language}")

    result = _find_faq_answer(request.question, request.language)

    if result:
        return result

    # No match found
    if request.language == "en":
        return GuestInfoResponse(
            answer="I couldn't find specific information about your question. For detailed assistance, identity verification may be required. Would you like to verify your identity or speak with a human operator?",
            source="System",
        )
    return GuestInfoResponse(
        answer="मैं आपके प्रश्न के बारे में विशिष्ट जानकारी नहीं ढूंढ सका। विस्तृत सहायता के लिए पहचान सत्यापन आवश्यक हो सकता है। क्या आप अपनी पहचान सत्यापित करना चाहेंगे या किसी मानव ऑपरेटर से बात करना चाहेंगे?",
        source="सिस्टम",
    )
