"""
Appointment booking node.

Multi-turn flow:
1. Detect service type from conversation (or ask)
2. Check for existing appointment conflicts
3. Fetch available slots and present options
4. User selects a slot → book it

Uses the same pattern as status_check multi-app listing:
- Turn 1: list slots (don't mark completed → LangGraph returns here)
- Turn 2: user selects → book and mark completed
"""

import re

import httpx
from langchain_core.messages import AIMessage, HumanMessage

from agent.state import AgentState
from agent.logging_config import get_logger
from agent.nodes.utils import mark_completed, get_honorific, format_date_spoken, format_time_spoken, api_base, trusted_headers

logger = get_logger(__name__)

API_BASE = api_base()

SERVICE_TYPES = {
    "passport": {
        "hi": "पासपोर्ट",
        "en": "passport",
        "keywords_hi": ["पासपोर्ट", "passport"],
        "keywords_en": ["passport", "pasport"],
    },
    "id_card": {
        "hi": "आधार कार्ड",
        "en": "ID card",
        "keywords_hi": ["आधार", "आधार कार्ड", "पहचान पत्र", "aadhaar"],
        "keywords_en": ["id card", "identity card", "aadhaar"],
    },
    "driver_license": {
        "hi": "ड्राइविंग लाइसेंस",
        "en": "driver's license",
        "keywords_hi": ["ड्राइविंग लाइसेंस", "लाइसेंस", "licence", "license"],
        "keywords_en": ["driver", "license", "licence", "driving"],
    },
    "civil_registry": {
        "hi": "नागरिक पंजीकरण",
        "en": "civil registry",
        "keywords_hi": ["जन्म प्रमाण पत्र", "निवास", "विवाह", "पंजीकरण", "janm praman"],
        "keywords_en": ["civil", "birth certificate", "residence", "marriage"],
    },
}

# Slot selection keywords
SLOT_KEYWORDS = {
    "1": 0, "one": 0, "first": 0, "पहला": 0, "ek": 0,
    "2": 1, "two": 1, "second": 1, "दूसरा": 1, "do": 1,
    "3": 2, "three": 2, "third": 2, "तीसरा": 2, "teen": 2,
}


def _normalize(text: str) -> str:
    """Normalize text for matching."""
    return text.lower()


def _detect_service_type(messages: list, language: str) -> str | None:
    """Try to detect service type from conversation history."""
    for msg in reversed(messages[-4:]):
        if not isinstance(msg, HumanMessage) and getattr(msg, "type", "") != "human":
            continue
        normalized = _normalize(msg.content)
        for svc_type, info in SERVICE_TYPES.items():
            # Both keyword sets: a Hindi speaker may say "ID card"
            # and an English speaker "janm praman patra"; asking
            # again for a slot already given helps nobody.
            for keyword in info["keywords_hi"] + info["keywords_en"]:
                if _normalize(keyword) in normalized:
                    return svc_type
    return None


def _fetch_appointments(citizen_id: int) -> list[dict]:
    """Call government API to get existing appointments."""
    try:
        r = httpx.get(f"{API_BASE}/appointments/{citizen_id}", headers=trusted_headers(), timeout=5.0)
        if r.status_code == 200:
            return r.json()
        return []
    except httpx.RequestError:
        return []


def _fetch_available_slots(service_type: str) -> list[dict]:
    """Fetch available appointment slots from API."""
    try:
        r = httpx.get(f"{API_BASE}/appointments/slots/{service_type}", timeout=5.0)
        if r.status_code == 200:
            return r.json()
        return []
    except httpx.RequestError:
        return []


def _book_via_api(citizen_id: int, service_type: str, preferred_date: str | None) -> tuple[dict | None, str | None]:
    """Call government API to book appointment."""
    try:
        payload = {
            "citizen_id": citizen_id,
            "service_type": service_type,
            "preferred_date": preferred_date,
        }
        r = httpx.post(f"{API_BASE}/appointments", json=payload, headers=trusted_headers(), timeout=5.0)
        if r.status_code == 200:
            return r.json(), None

        error_detail = ""
        if r.headers.get("content-type", "").startswith("application/json"):
            detail = r.json().get("detail", "")
            error_detail = str(detail) if not isinstance(detail, str) else detail
        logger.warning(f"Appointment API returned {r.status_code}: {error_detail}")
        return None, error_detail

    except httpx.RequestError as e:
        logger.error(f"Appointment API unreachable: {e}")
        return None, "service_unavailable"


def _detect_slot_selection(messages: list, slots: list[dict]) -> dict | None:
    """Check if user's last message selects one of the offered slots."""
    last_msg = ""
    for m in reversed(messages):
        if isinstance(m, HumanMessage) or getattr(m, "type", "") == "human":
            last_msg = _normalize(m.content)
            break

    if not last_msg or not slots:
        return None

    # Check for number/ordinal keywords ("first", "1", "second", etc.)
    # Word boundaries matter: substring matching read "do" inside
    # "don't" and "2" inside a year as a slot choice, booking a
    # slot the citizen never picked.
    for keyword, idx in SLOT_KEYWORDS.items():
        if idx < len(slots) and re.search(
                r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", last_msg):
            return slots[idx]

    # Check for date/office keywords in the message
    for slot in slots:
        if slot["date"] in last_msg or _normalize(slot["office"]) in last_msg:
            return slot

    return None


def _slots_were_offered(messages: list) -> bool:
    """Check if slots were already listed in a previous turn."""
    for m in reversed(messages):
        if isinstance(m, AIMessage) or getattr(m, "type", "") == "ai":
            content = m.content.lower()
            offered_en = "option" in content and "which" in content
            offered_hi = ("विकल्प" in content or "option" in content) and ("कौन सा" in content or "चुन" in content)
            if offered_en or offered_hi:
                return True
    return False


def appointment_book(state: AgentState) -> dict:
    """Book an appointment with slot selection flow."""
    profile = state.get("citizen_profile")
    language = state.get("language", "en")
    messages = state.get("messages", [])

    if not profile or not profile.get("citizen_id"):
        # A profile without citizen_id cannot book: ask for
        # verification instead of calling the API with None.
        msg = ("I need to verify your identity before booking an appointment."
               if language == "en" else
               "अपॉइंटमेंट बुक करने से पहले मुझे आपकी पहचान की पुष्टि करनी होगी।")
        return {
            "messages": [AIMessage(content=msg)],
            "completed_intents": mark_completed(state, "appointment_book"),
            "service_node_name": "appointment_book",
            "api_calls_count": 0,
        }

    first_name = get_honorific(profile, language)
    citizen_id = profile.get("citizen_id")

    # Detect service type from conversation
    service_type = _detect_service_type(messages, language)

    if not service_type:
        if language == "en":
            msg = (f"{first_name}, which service would you like to book an appointment for? "
                   f"Passport, ID card, driver's license, or civil registry?")
        else:
            msg = (f"{first_name}, आप किस सेवा के लिए अपॉइंटमेंट लेना चाहते हैं? "
                   f"पासपोर्ट, आधार कार्ड, ड्राइविंग लाइसेंस या नागरिक पंजीकरण?")
        return {"messages": [AIMessage(content=msg)], "service_node_name": "appointment_book", "api_calls_count": 0}

    svc_name = SERVICE_TYPES[service_type]["hi" if language == "hi" else "en"]

    # Check for existing appointment conflict
    _api_calls = 0
    if citizen_id:
        existing = _fetch_appointments(citizen_id)
        _api_calls += 1
        conflicts = [a for a in existing
                     if a.get("service_type") == service_type and a.get("status") == "confirmed"]
        if conflicts:
            a = conflicts[0]
            if language == "en":
                msg = (f"{first_name}, you already have a confirmed {svc_name} appointment "
                       f"on {format_date_spoken(a['appointment_date'])} at {format_time_spoken(a['appointment_time'])}. "
                       f"Would you like to book for a different service?")
            else:
                msg = (f"{first_name}, आपकी {svc_name} सेवा की अपॉइंटमेंट पहले से {a['appointment_date']} को "
                       f"{a['appointment_time']} बजे तय है। "
                       f"क्या आप किसी दूसरी सेवा के लिए अपॉइंटमेंट लेना चाहेंगे?")
            return {
                "messages": [AIMessage(content=msg)],
                "completed_intents": mark_completed(state, "appointment_book"),
                "service_node_name": "appointment_book",
                "api_calls_count": _api_calls,
            }

    # Fetch available slots
    slots = _fetch_available_slots(service_type)
    _api_calls += 1

    if not slots:
        if language == "en":
            msg = (f"{first_name}, there are no available {svc_name} slots right now. "
                   f"Please try again later or please try again after some time.")
        else:
            msg = (f"{first_name}, अभी {svc_name} सेवा के लिए कोई खाली समय नहीं है। "
                   f"कृपया कुछ समय बाद फिर कोशिश करें।")
        return {
            "messages": [AIMessage(content=msg)],
            "completed_intents": mark_completed(state, "appointment_book"),
            "service_node_name": "appointment_book",
            "api_calls_count": _api_calls,
        }

    # Check if user is selecting from previously offered slots
    unclear_selection = False
    if _slots_were_offered(messages):
        selected = _detect_slot_selection(messages, slots)
        if selected:
            result, error = _book_via_api(citizen_id, service_type, selected["date"])
            _api_calls += 1

            if result:
                date = result.get("appointment_date", "")
                time_str = result.get("appointment_time", "")
                office = result.get("office", "")

                if language == "en":
                    msg = (f"{first_name}, your {svc_name} appointment has been confirmed. "
                           f"{format_date_spoken(date)} at {format_time_spoken(time_str)}, {office}. "
                           f"Please bring your ID card and any required documents.")
                else:
                    msg = (f"{first_name}, आपकी {svc_name} अपॉइंटमेंट तय हो गई है। "
                           f"तारीख़: {date}, समय: {time_str}, स्थान: {office}। "
                           f"कृपया अपना आधार कार्ड और ज़रूरी दस्तावेज़ साथ लाएँ।")
            else:
                if language == "en":
                    msg = (f"{first_name}, I wasn't able to book that slot. "
                           f"Please try again later or please try again after some time.")
                else:
                    msg = (f"{first_name}, मैं यह समय बुक नहीं कर पाया। "
                           f"कृपया कुछ समय बाद फिर कोशिश करें।")

            logger.info(f"Appointment booked | citizen_id={citizen_id} | type={service_type} | slot={selected} | success={bool(result)}")

            return {
                "messages": [AIMessage(content=msg)],
                "completed_intents": mark_completed(state, "appointment_book"),
                "service_node_name": "appointment_book",
                "api_calls_count": _api_calls,
            }

        # Slots were offered but the reply named none of them:
        # say so plainly and re-ask, instead of silently repeating
        # the same list as if it were the first turn.
        unclear_selection = True

    # Present available slots — don't mark completed so we come back
    if language == "en":
        msg = (f"{first_name}, I could not tell which option you mean. "
               f"Please say option 1, 2 or 3. " if unclear_selection else
               f"{first_name}, here are the available {svc_name} slots. ")
        for i, slot in enumerate(slots, 1):
            msg += f"Option {i}: {format_date_spoken(slot['date'])} at {format_time_spoken(slot['time'])}, {slot['office']}. "
        msg += "Which one would you prefer?"
    else:
        msg = (f"{first_name}, मुझे समझ नहीं आया कि आप कौन सा विकल्प चाहते हैं। "
               f"कृपया विकल्प 1, 2 या 3 कहिए। " if unclear_selection else
               f"{first_name}, {svc_name} सेवा के लिए खाली समय ये हैं। ")
        for i, slot in enumerate(slots, 1):
            msg += f"विकल्प {i}: {slot['date']} को {slot['time']} बजे, {slot['office']}। "
        msg += "आप कौन सा समय लेना चाहेंगे?"

    logger.info(f"Appointment slots offered | citizen_id={citizen_id} | type={service_type} | count={len(slots)}")

    # Don't mark completed — user needs to select
    return {
        "messages": [AIMessage(content=msg)],
        "service_node_name": "appointment_book",
        "api_calls_count": _api_calls,
    }
