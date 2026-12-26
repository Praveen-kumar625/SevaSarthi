"""Cycles 19-20: slot-filling / handoff packet + docs accuracy.

Cycle 19: complaint missing-slot prompts (Hindi/English, ask
once), appointment unclear slot selection + word-boundary slot
matching, cross-language service/document detection, citizen_id
guard, structured escalation handoff packet.
Cycle 20: the three architecture docs must not overclaim auth
gates, BYOK, the citation gate, or the 10-node graph.
Key-free: API/LLM calls are monkeypatched, no network.
"""

import pathlib

import pytest
from langchain_core.messages import AIMessage, HumanMessage

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROFILE = {"first_name": "John", "citizen_id": 21, "gender": "M"}


def make_state(**overrides):
    defaults = {
        "messages": [HumanMessage(content="test")],
        "auth_status": "unauthenticated",
        "citizen_profile": None,
        "current_intent": "unknown",
        "completed_intents": [],
        "workflow_node": None,
        "rag_query": None,
        "rag_score": None,
        "timing_intent_classify": None,
        "timing_service_node": None,
        "service_node_name": None,
        "tool_chain_triggered": None,
        "api_calls_count": None,
        "prompt_version": "v1.0",
        "language": "en",
    }
    defaults.update(overrides)
    return defaults


# --- Complaint slot-filling -------------------------------------------

def test_bare_complaint_asks_missing_slots_english():
    from agent.nodes.complaint import complaint
    result = complaint(make_state(
        messages=[HumanMessage(content="I want to file a complaint")]))
    msg = result["messages"][-1].content
    assert "what happened, and which service or office" in msg
    assert "complaint" not in result.get("completed_intents", [])


def test_bare_complaint_asks_missing_slots_hindi():
    from agent.nodes.complaint import complaint
    result = complaint(make_state(
        language="hi",
        messages=[HumanMessage(content="मुझे शिकायत करनी है")]))
    msg = result["messages"][-1].content
    assert "क्या हुआ, और यह किस सेवा या कार्यालय" in msg
    assert "complaint" not in result.get("completed_intents", [])


def test_complaint_reply_fills_slots_and_completes():
    from agent.nodes.complaint import complaint
    result = complaint(make_state(messages=[
        HumanMessage(content="I want to file a complaint"),
        AIMessage(content="Please tell me: what happened, and which "
                          "service or office is it about?"),
        HumanMessage(content="Passport office staff made me wait "
                             "three hours"),
    ]))
    assert "noted your complaint in this demo" in \
        result["messages"][-1].content
    assert "complaint" in result["completed_intents"]


def test_complaint_asks_only_once():
    from agent.nodes.complaint import complaint
    result = complaint(make_state(messages=[
        HumanMessage(content="complaint hai"),
        AIMessage(content="क्या हुआ, और यह किस सेवा या कार्यालय के "
                          "बारे में है?"),
        HumanMessage(content="bas complaint hai"),
    ]))
    assert "complaint" in result["completed_intents"]


def test_substantive_complaint_not_interrogated():
    from agent.nodes.complaint import complaint
    result = complaint(make_state(messages=[
        HumanMessage(content="The passport office staff was rude "
                             "and my application is pending")]))
    assert "what happened" not in result["messages"][-1].content
    assert "complaint" in result["completed_intents"]


# --- Appointment slot-filling ------------------------------------------

@pytest.fixture
def appointment_api(monkeypatch):
    import agent.nodes.appointment_book as ab
    monkeypatch.setattr(ab, "_fetch_appointments", lambda cid: [])
    monkeypatch.setattr(ab, "_fetch_available_slots", lambda svc: [
        {"office": "Passport Seva Kendra, Delhi",
         "date": "2026-05-01", "time": "10:00"},
        {"office": "Passport Seva Kendra, Delhi",
         "date": "2026-05-01", "time": "14:00"},
        {"office": "Passport Seva Kendra, Mumbai",
         "date": "2026-05-02", "time": "09:00"},
    ])
    monkeypatch.setattr(ab, "_book_via_api",
                        lambda *a, **k: (None, "service_unavailable"))
    return ab


OFFERED = AIMessage(content="Here are the available passport slots. "
                            "Option 1: May 1st at 10 AM. Option 2: "
                            "May 1st at 2 PM. Which one would you prefer?")


def test_unclear_slot_selection_reasks_plainly(appointment_api):
    result = appointment_api.appointment_book(make_state(
        citizen_profile=PROFILE,
        messages=[HumanMessage(content="passport appointment"),
                  OFFERED,
                  HumanMessage(content="hmm, sochta hoon")]))
    msg = result["messages"][-1].content
    assert "could not tell which option" in msg
    assert "Option 1" in msg and "Which one" in msg
    assert "appointment_book" not in result.get("completed_intents", [])


def test_dont_does_not_select_slot_two(appointment_api):
    # Substring matching used to read "do" inside "don't".
    result = appointment_api.appointment_book(make_state(
        citizen_profile=PROFILE,
        messages=[HumanMessage(content="passport appointment"),
                  OFFERED,
                  HumanMessage(content="I don't know yet")]))
    assert "could not tell which option" in \
        result["messages"][-1].content


def test_year_does_not_select_slot(appointment_api):
    slots = [{"office": "Delhi", "date": "2026-05-01", "time": "10:00"}]
    assert appointment_api._detect_slot_selection(
        [HumanMessage(content="sometime in 2026")], slots) is None


def test_cross_language_service_detection(appointment_api):
    detect = appointment_api._detect_service_type
    assert detect([HumanMessage(content="ID card appointment")],
                  "hi") == "id_card"
    assert detect([HumanMessage(content="janm praman patra")],
                  "en") == "civil_registry"


def test_appointment_profile_without_citizen_id_asks_verify(
        appointment_api):
    result = appointment_api.appointment_book(make_state(
        citizen_profile={"first_name": "John"},
        messages=[HumanMessage(content="passport appointment")]))
    assert "verify your identity" in result["messages"][-1].content


# --- Document slot-filling ----------------------------------------------

def test_cross_language_document_detection():
    from agent.nodes.document_request import _detect_document_type
    assert _detect_document_type(
        [HumanMessage(content="birth certificate chahiye")],
        "hi") == "birth_certificate"
    assert _detect_document_type(
        [HumanMessage(content="janm praman patra chahiye")],
        "en") == "birth_certificate"


def test_document_profile_without_citizen_id_asks_verify():
    from agent.nodes.document_request import document_request
    result = document_request(make_state(
        citizen_profile={"first_name": "John"},
        messages=[HumanMessage(content="birth certificate")]))
    assert "verify your identity" in result["messages"][-1].content


# --- Escalation handoff packet -------------------------------------------

def test_handoff_packet_carries_structured_context(monkeypatch):
    import agent.nodes.escalate as esc
    sent = {}

    class FakeResponse:
        status_code = 200

    def fake_post(url, json, timeout):
        sent.update(json)
        return FakeResponse()

    monkeypatch.setattr(esc.httpx, "post", fake_post)
    ok = esc._log_handoff(
        session_id="escalate-test", reason="caller_request",
        summary="Citizen wants an officer.", language="en",
        current_intent="appointment_book",
        completed_intents=["faq"], authenticated=True)
    assert ok is True
    assert sent["current_intent"] == "appointment_book"
    assert sent["completed_intents"] == ["faq"]
    assert sent["authenticated"] is True
    assert "citizen_id" not in sent


def test_handoff_packet_rejection_is_reported(monkeypatch):
    import agent.nodes.escalate as esc

    class FakeResponse:
        status_code = 500

    monkeypatch.setattr(esc.httpx, "post",
                        lambda url, json, timeout: FakeResponse())
    assert esc._log_handoff("s", "caller_request", "x", "en") is False


def test_handoff_request_defaults_keep_old_callers_valid():
    from api.handoff import HandoffRequest
    req = HandoffRequest(session_id="s", reason="caller_request")
    assert req.current_intent == ""
    assert req.completed_intents == []
    assert req.authenticated is False


# --- Cycle 20: docs must not overclaim -----------------------------------

def _doc(name):
    return (ROOT / "docs" / name).read_text(encoding="utf-8")


def test_architecture_states_ten_nodes_no_service_router_step():
    arch = _doc("ARCHITECTURE.md")
    assert "10 nodes" in arch
    assert "IC --> SR" not in arch
    assert "service_router -> status_check" not in arch


def test_docs_cover_auth_byok_citation_gate():
    for name in ("ARCHITECTURE.md", "API_CONTRACTS.md",
                 "INTEGRATION_MAP.md"):
        text = _doc(name)
        assert "X-User-Api-Key" in text, name
        assert "X-SevaSarthi-Trusted" in text, name
        assert "citation" in text.lower(), name


def test_decision_log_records_byok_auth_citation():
    log = _doc("DECISION_LOG.md").lower()
    assert "byok" in log
    assert "trusted" in log
    assert "citation gate" in log
