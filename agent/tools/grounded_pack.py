"""Grounded knowledge pack loader (cycle 21, own code).

Reads data/grounded_pack.json: passport / driving licence / birth
certificate facts with official URLs and the accessed date, from the
expert research report sections 9-10. The passport fee conflict
(Rs 2,500 fee document vs Rs 1,500 Lucknow advisory, both official,
accessed 2026-12-26) is data, not a prompt hope: faq_answer checks
``conflict_reply`` before speaking any passport fee, so an uncertain
fee is never presented as final. Cite-or-refuse wording lives in the
pack so Hindi and English stay in one reviewed place.

Pure stdlib, cached after first load; a missing/corrupt pack returns
empty structures (faq then falls back to RAG + citation gate).
"""

# Author: Praveen Kumar Jayswal

import json
from functools import lru_cache
from pathlib import Path

_PACK_PATH = Path(__file__).resolve().parents[2] / "data" / "grounded_pack.json"

_FEE_WORDS = ("fee", "fees", "cost", "price", "charge", "charges",
              "शुल्क", "फीस", "कितना", "kitna", "paisa", "paise", "रुपये")


@lru_cache(maxsize=1)
def load_pack() -> dict:
    try:
        return json.loads(_PACK_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def match_service(query: str) -> str | None:
    """Pack service key named in the query, else None (no guessing)."""
    text = (query or "").lower()
    for key, service in load_pack().get("services", {}).items():
        if any(word in text for word in service.get("keywords", [])):
            return key
    return None


def is_fee_query(query: str) -> bool:
    text = (query or "").lower()
    return any(word in text for word in _FEE_WORDS)


def pack_context(service_key: str) -> str:
    """Citable context lines: fact + source URL + accessed date."""
    service = load_pack().get("services", {}).get(service_key, {})
    lines = []
    for fact in service.get("facts", []):
        lines.append(
            f"{fact['text_en']} [source: {fact['source_url']}, "
            f"accessed {fact['accessed']}, status: {fact['status']}]"
        )
    for conflict in service.get("conflicts", []):
        lines.append(
            f"CONFLICT ({conflict['topic']}): sources "
            f"{' and '.join(conflict['sources'])} disagree "
            f"(accessed {conflict['accessed']}). Product rule: "
            f"{conflict['product_rule']}."
        )
    return "\n".join(lines)


def pack_sources(service_key: str) -> list[str]:
    """Fact texts as citation-gate sources (values must appear here)."""
    service = load_pack().get("services", {}).get(service_key, {})
    return [
        f"{fact['text_en']} {fact['source_url']} accessed "
        f"{fact['accessed']}"
        for fact in service.get("facts", [])
    ]


def conflict_reply(service_key: str, language: str) -> str | None:
    """Deterministic reply when the service fee is conflicted."""
    service = load_pack().get("services", {}).get(service_key, {})
    for conflict in service.get("conflicts", []):
        if conflict.get("product_rule") == \
                "must_not_present_uncertain_fee_as_final":
            return conflict["reply_hi" if language == "hi" else "reply_en"]
    return None


def cite_or_refuse(language: str) -> str:
    wording = load_pack().get("cite_or_refuse", {})
    return wording.get("refusal_hi" if language == "hi" else "refusal_en", "")

_DOCUMENT_WORDS = (
    "document", "documents", "dastavej", "दस्तावेज़", "दस्तावेज",
    "kagaz", "कागज", "कागज़", "proof", "required", "kaun se",
    "कौन से", "kya chahiye", "क्या चाहिए", "what is needed",
    "what do i need",
)


def is_document_query(query: str) -> bool:
    text = (query or "").lower()
    return any(word in text for word in _DOCUMENT_WORDS)


_DOCUMENT_REPLIES = {
    "passport": {
        "en": (
            "For a passport, date-of-birth proof is one of birth "
            "certificate, matriculation certificate, PAN, driving "
            "licence or EPIC if you were born before 1 Oct 2023; if "
            "born on or after that date, the birth certificate is "
            "needed. Address documents are listed on Passport Seva, "
            "and for Tatkaal any 3 listed documents are needed. "
            "Source: Passport Seva (passportindia.gov.in), accessed "
            "2026-12-26. Please confirm the full list there before "
            "applying."
        ),
        "hi": (
            "पासपोर्ट के लिए जन्म तिथि का प्रमाण चाहिए। 1 Oct 2023 से "
            "पहले जन्म हुआ है तो जन्म प्रमाण पत्र, मैट्रिक प्रमाण पत्र, "
            "PAN, ड्राइविंग लाइसेंस या EPIC में से एक चलेगा। उसके बाद "
            "जन्म हुआ है तो जन्म प्रमाण पत्र चाहिए। पते के दस्तावेज़ "
            "Passport Seva पर सूची में दिए हैं, और Tatkaal के लिए सूची "
            "के कोई 3 दस्तावेज़ चाहिए। स्रोत: Passport Seva "
            "(passportindia.gov.in), accessed 2026-12-26. आवेदन से "
            "पहले पूरी सूची वहीं पुष्टि करें।"
        ),
    },
    "driving_licence": {
        "en": (
            "For a driving licence, apply at sarathi.parivahan.gov.in, "
            "select your state, and visit the RTO on the scheduled "
            "date with the original documents and the fee slip. Form 1 "
            "is needed, and Form 1A medical certificate if your age "
            "is 40 or above. For the permanent licence, Form 4 and a "
            "learner licence held for at least 30 days are needed. "
            "Source: Parivahan (parivahan.gov.in), accessed "
            "2026-12-26. The exact list varies by state, so confirm "
            "on Sarathi for your state."
        ),
        "hi": (
            "ड्राइविंग लाइसेंस के लिए sarathi.parivahan.gov.in पर आवेदन "
            "करें, अपना राज्य चुनें, और तय तारीख़ पर असली दस्तावेज़ और "
            "शुल्क की पर्ची लेकर RTO जाएँ। Form 1 चाहिए, और उम्र 40 या "
            "उससे अधिक है तो Form 1A चिकित्सा प्रमाण पत्र भी चाहिए। "
            "स्थायी लाइसेंस के लिए Form 4 और कम से कम 30 दिन पुराना "
            "learner licence चाहिए। स्रोत: Parivahan "
            "(parivahan.gov.in), accessed 2026-12-26. सही सूची राज्य "
            "के अनुसार बदलती है, इसलिए अपने राज्य के लिए Sarathi पर "
            "पुष्टि करें।"
        ),
    },
    "birth_certificate": {
        "en": (
            "For a birth certificate, first tell the place of birth, "
            "because the portal depends on the state. The national "
            "Civil Registration System portal is dc.crsorgi.gov.in, "
            "and several states run their own portals. Hospital "
            "births are reported by the hospital and home births by "
            "the household head. Source: Civil Registration System "
            "(dc.crsorgi.gov.in), accessed 2026-12-26. Please confirm "
            "the documents on your state portal before applying."
        ),
        "hi": (
            "जन्म प्रमाण पत्र के लिए पहले जन्म का स्थान बताएँ, क्योंकि "
            "पोर्टल राज्य के अनुसार बदलता है। राष्ट्रीय Civil "
            "Registration System पोर्टल dc.crsorgi.gov.in है, और कई "
            "राज्यों के अपने पोर्टल भी हैं। अस्पताल में जन्म की सूचना "
            "अस्पताल देता है और घर पर जन्म की सूचना घर का मुखिया देता "
            "है। स्रोत: Civil Registration System (dc.crsorgi.gov.in), "
            "accessed 2026-12-26. आवेदन से पहले अपने राज्य के पोर्टल "
            "पर दस्तावेज़ पुष्टि करें।"
        ),
    },
}


def document_reply(service_key: str, language: str) -> str | None:
    """Deterministic documents answer from pack facts, with source.

    The pack facts are fee/process oriented, so an LLM told to answer
    only from context honestly fell back on documents questions live.
    This reply states only pack facts, cites portal + accessed date,
    and sends the citizen to confirm the full list officially.
    """
    replies = _DOCUMENT_REPLIES.get(service_key)
    if not replies:
        return None
    return replies["hi" if language == "hi" else "en"]
