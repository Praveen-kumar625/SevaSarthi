"""Cycles 13-14: deep-scan fixes + citation gate wired into faq_answer.

Deterministic only: LLM and RAG search are stubbed, no keys, no
network. Covers retrieval/LLM outage honesty, the deterministic
citation gate blocking invented figures, intent-classifier outage
default, escalate fallback + handoff packet, and scan leftovers
(identity name, Turkish example) staying fixed.
"""

from langchain_core.messages import AIMessage, HumanMessage

import agent.nodes.escalate as esc
import agent.nodes.faq_answer as fa
import agent.nodes.intent_classify as ic
from rag.retriever import RetrievalResult


def _state(query="What is the passport fee?", language="en"):
    return {
        "messages": [HumanMessage(content=query)],
        "language": language,
        "current_intent": "faq",
        "completed_intents": [],
    }


def _stub_llm(monkeypatch, module, content):
    stub = type("StubLLM", (), {
        "invoke": lambda self, msgs: AIMessage(content=content)})()
    monkeypatch.setattr(module, "get_llm", lambda temperature=0: stub)


def _boom_llm(monkeypatch, module):
    def _raise(temperature=0):
        raise RuntimeError("provider down")
    monkeypatch.setattr(module, "get_llm", _raise)


def _grounded(monkeypatch, text="Passport fee is ₹1,500 for standard processing."):
    monkeypatch.setattr(fa, "search", lambda **kw: [RetrievalResult(
        text=text, score=0.9, title="Fees", category="passport",
        doc_type="faq")])


# --- Cycle 14: citation gate wired into faq_answer ---

def test_gate_blocks_invented_fee(monkeypatch):
    _grounded(monkeypatch)
    _stub_llm(monkeypatch, fa, "The passport fee is ₹500.")
    result = fa.faq_answer(_state())
    msg = result["messages"][-1].content
    assert "500" not in msg
    assert "verified figure" in msg
    assert result["tool_chain_triggered"] == "faq->citation_gate_blocked"


def test_gate_allows_supported_fee(monkeypatch):
    # Cycle 21: passport fee is conflicted in the grounded pack, so
    # the supported-fee path is exercised on driving licence instead.
    _grounded(monkeypatch, "Driving licence issue fee is ₹200.")
    _stub_llm(monkeypatch, fa, "The driving licence issue fee is ₹200.")
    result = fa.faq_answer(_state("What is the driving licence fee?"))
    assert "200" in result["messages"][-1].content
    assert result["tool_chain_triggered"] == "faq->grounded_pack"


def test_gate_blocks_figure_with_no_context(monkeypatch):
    monkeypatch.setattr(fa, "search", lambda **kw: [])
    _stub_llm(monkeypatch, fa, "The fee is ₹200, pay at the counter.")
    result = fa.faq_answer(_state())
    assert "200" not in result["messages"][-1].content
    assert result["tool_chain_triggered"] == "faq->citation_gate_blocked"


def test_gate_allows_number_free_edge_answer(monkeypatch):
    monkeypatch.setattr(fa, "search", lambda **kw: [])
    _stub_llm(monkeypatch, fa,
              "I am SevaSarthi, an AI assistant. I can help with status, "
              "appointments, documents and complaints.")
    result = fa.faq_answer(_state("Are you a robot?"))
    assert "SevaSarthi" in result["messages"][-1].content
    assert result["tool_chain_triggered"] is None


def test_gate_blocked_hindi_wording(monkeypatch):
    _grounded(monkeypatch)
    _stub_llm(monkeypatch, fa, "शुल्क ₹500 है।")
    result = fa.faq_answer(_state("शुल्क कितना है?", language="hi"))
    msg = result["messages"][-1].content
    assert "500" not in msg
    assert "पक्की जानकारी" in msg


# --- Cycle 13: outage honesty ---

def test_faq_retrieval_outage_does_not_crash(monkeypatch):
    def _search_boom(**kw):
        raise RuntimeError("pinecone not configured")
    monkeypatch.setattr(fa, "search", _search_boom)
    _stub_llm(monkeypatch, fa, "I don't have that information right now.")
    result = fa.faq_answer(_state())
    assert "don't have" in result["messages"][-1].content
    assert result["rag_score"] == 0.0


def test_faq_llm_outage_no_information_reply(monkeypatch):
    _grounded(monkeypatch)
    _boom_llm(monkeypatch, fa)
    result = fa.faq_answer(_state())
    assert "couldn't find sufficient information" in \
        result["messages"][-1].content


def test_intent_llm_outage_defaults_to_faq(monkeypatch):
    _boom_llm(monkeypatch, ic)
    result = ic.intent_classify(_state("mera status batao"))
    assert result["current_intent"] == "faq"


def test_escalate_llm_outage_honest_fallback_and_packet(monkeypatch):
    monkeypatch.setattr(esc, "_ENABLE_TRANSFER", False)
    monkeypatch.setattr(esc, "_TRANSFER_NUMBER", "")
    _boom_llm(monkeypatch, esc)
    captured = {}
    monkeypatch.setattr(esc, "_log_handoff",
                        lambda **kw: captured.update(kw))
    result = esc.escalate(_state("I want to speak to an officer"))
    msg = result["messages"][-1].content
    assert "noted" in msg
    assert "cannot connect" in msg
    # Packet: random session id, never citizen message text; summary sent.
    assert captured["session_id"].startswith("escalate-")
    assert "officer" not in captured["session_id"]
    assert captured["summary"]
    assert captured["reason"] == "caller_request"


def test_scan_leftovers_stay_fixed():
    import agent.nodes.service_router as sr
    assert "You are SevaSarthi" in sr.ROUTER_PROMPT
    assert "You are Praveen" not in sr.ROUTER_PROMPT
    assert "ile bitiyor" not in ic.INTENT_SYSTEM_PROMPT
    assert "aakhri ank" in ic.INTENT_SYSTEM_PROMPT
