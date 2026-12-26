"""Cycles 21-22: grounded pack conflict/cite-or-refuse + CI/docs guards.

Deterministic, no keys/network. Passport fee must never be presented
as final while two official sources disagree (Rs 2,500 fee document
vs Rs 1,500 Lucknow advisory, accessed 2026-12-26).
"""

import json
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage

import agent.nodes.faq_answer as fa
from agent.tools.grounded_pack import (
    cite_or_refuse, conflict_reply, load_pack, match_service, pack_context,
)

REPO = Path(__file__).resolve().parent.parent


def _state(query, language="en"):
    return {"messages": [HumanMessage(content=query)],
            "language": language, "current_intent": "faq",
            "completed_intents": []}


def _stub(monkeypatch, content):
    stub = type("StubLLM", (), {
        "invoke": lambda self, msgs: AIMessage(content=content)})()
    monkeypatch.setattr(fa, "get_llm", lambda temperature=0: stub)
    monkeypatch.setattr(fa, "search", lambda **kw: [])


# --- Cycle 21: pack shape, conflict flag, cite-or-refuse ---

def test_pack_three_services_official_urls_and_date():
    pack = load_pack()
    assert pack["accessed"] == "2026-12-26"
    assert set(pack["services"]) == {
        "passport", "driving_licence", "birth_certificate"}
    for service in pack["services"].values():
        for fact in service["facts"]:
            assert fact["accessed"] == "2026-12-26"
            assert fact["source_url"].startswith("https://")
            assert fact["status"]


def test_passport_fee_conflict_flagged_not_final():
    conflict = load_pack()["services"]["passport"]["conflicts"][0]
    assert conflict["values_inr"] == [2500, 1500]
    assert conflict["product_rule"] == \
        "must_not_present_uncertain_fee_as_final"
    assert "feeDocument" in conflict["sources"][0]
    assert "LKO_OFF_AD_REG" in conflict["sources"][1]
    assert "CONFLICT" in pack_context("passport")


def test_birth_pack_refuses_national_late_fee():
    facts = load_pack()["services"]["birth_certificate"]["facts"]
    assert any("Do not quote a national late fee" in f["text_en"]
               for f in facts)
    assert all(f["source_type"] != "official" for f in facts)


def test_cite_or_refuse_wording_both_languages():
    assert "verified figure" in cite_or_refuse("en")
    assert "पक्की जानकारी" in cite_or_refuse("hi")
    assert "final passport fee" in conflict_reply("passport", "en")
    assert "अंतिम शुल्क" in conflict_reply("passport", "hi")
    assert conflict_reply("driving_licence", "en") is None


def test_match_service_no_guess():
    assert match_service("पासपोर्ट शुल्क कितना है?") == "passport"
    assert match_service("driving licence renewal fee") == "driving_licence"
    assert match_service("birth certificate kaise banega") == "birth_certificate"
    assert match_service("weather today") is None


def test_faq_passport_fee_conflict_reply_replaces_quoted_fee(monkeypatch):
    _stub(monkeypatch, "The passport fee is ₹1,500.")
    result = fa.faq_answer(_state("What is the passport fee?"))
    msg = result["messages"][-1].content
    assert "1,500" not in msg and "2,500" not in msg
    assert "final passport fee" in msg
    assert result["tool_chain_triggered"] == "faq->grounded_pack_conflict"


def test_faq_passport_fee_conflict_reply_hindi(monkeypatch):
    _stub(monkeypatch, "शुल्क ₹2,500 है।")
    result = fa.faq_answer(_state("पासपोर्ट शुल्क कितना है?", language="hi"))
    msg = result["messages"][-1].content
    assert "2,500" not in msg
    assert "अंतिम शुल्क" in msg


def test_faq_dl_fee_supported_by_pack(monkeypatch):
    _stub(monkeypatch, "Driving licence issue fee is ₹200; state charges extra.")
    result = fa.faq_answer(_state("What is the driving licence fee?"))
    assert "₹200" in result["messages"][-1].content
    assert result["tool_chain_triggered"] == "faq->grounded_pack"


def test_faq_invented_dl_fee_still_gate_blocked(monkeypatch):
    _stub(monkeypatch, "Driving licence fee is ₹999.")
    result = fa.faq_answer(_state("What is the driving licence fee?"))
    assert "999" not in result["messages"][-1].content
    assert result["tool_chain_triggered"] == "faq->citation_gate_blocked"


# --- Cycle 22: CI / compose / docs guards (text-level, no secrets) ---

def test_ci_workflow_mocked_no_secrets():
    ci = (REPO / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for needle in ("pytest", "npm test", "test:e2e", "playwright install"):
        assert needle in ci
    assert "secrets." not in ci
    assert "OPENAI_API_KEY" not in ci


def test_compose_and_docs_exist_and_honest():
    compose = (REPO / "docker-compose.yml").read_text(encoding="utf-8")
    assert "ollama" in compose.lower()
    assert "OPENAI_API_KEY" not in compose
    for name in ("SECURITY_OWASP.md", "DEMO_RESILIENCE.md", "EVAL_TABLE.md"):
        text = (REPO / "docs" / name).read_text(encoding="utf-8")
        assert len(text) > 400, name
    owasp = (REPO / "docs/SECURITY_OWASP.md").read_text(encoding="utf-8")
    for code in ("LLM01", "LLM02", "LLM06", "LLM09", "LLM10"):
        assert code in owasp
    assert "Gap" in owasp


def test_grounded_pack_json_parses():
    data = json.loads(
        (REPO / "data/grounded_pack.json").read_text(encoding="utf-8"))
    assert data["services"]["passport"]["portal"].endswith("passportindia.gov.in")
