"""Live bug: documents questions fell back instead of grounded pack.

English passport documents and Hindi driving licence documents both
returned the knowledge-base fallback on the deployed citizen chat.
Deterministic grounded reply must answer Hindi/English/Roman Hindi
with source + accessed date, without needing the LLM.
"""

from langchain_core.messages import AIMessage, HumanMessage

import agent.nodes.faq_answer as fa
from agent.tools.grounded_pack import document_reply, is_document_query


def _state(query, language="en"):
    return {"messages": [HumanMessage(content=query)],
            "language": language, "current_intent": "faq",
            "completed_intents": []}


def _no_llm(monkeypatch):
    def boom(temperature=0):
        raise AssertionError("LLM must not be needed for documents")
    monkeypatch.setattr(fa, "get_llm", boom)
    monkeypatch.setattr(fa, "search", lambda **kw: [])


def test_english_passport_documents_grounded(monkeypatch):
    _no_llm(monkeypatch)
    result = fa.faq_answer(_state(
        "What documents are needed for a passport?"))
    text = result["messages"][0].content
    assert result["tool_chain_triggered"] == "faq->grounded_pack_documents"
    assert "birth certificate" in text
    assert "passportindia.gov.in" in text
    assert "2026-12-26" in text
    assert "knowledge base" not in text


def test_hindi_driving_licence_documents_grounded(monkeypatch):
    _no_llm(monkeypatch)
    result = fa.faq_answer(_state(
        "ड्राइविंग लाइसेंस के लिए कौन से दस्तावेज़ चाहिए?",
        language="hi"))
    text = result["messages"][0].content
    assert result["tool_chain_triggered"] == "faq->grounded_pack_documents"
    assert "Form 1" in text and "RTO" in text
    assert "parivahan.gov.in" in text
    assert "2026-12-26" in text


def test_roman_hindi_passport_documents(monkeypatch):
    _no_llm(monkeypatch)
    result = fa.faq_answer(_state(
        "passport ke liye documents kya chahiye", language="hi"))
    assert result["tool_chain_triggered"] == "faq->grounded_pack_documents"
    assert "Passport Seva" in result["messages"][0].content


def test_birth_certificate_documents(monkeypatch):
    _no_llm(monkeypatch)
    result = fa.faq_answer(_state(
        "janm praman patra ke liye documents kya chahiye"))
    text = result["messages"][0].content
    assert "dc.crsorgi.gov.in" in text
    assert "2026-12-26" in text


def test_fee_query_not_hijacked_by_documents():
    assert is_document_query("passport documents and fee")
    assert document_reply("passport", "en")
    # faq_answer guards with not is_fee_query, so fee+documents still
    # reaches the conflict/cite-or-refuse path (covered elsewhere).
