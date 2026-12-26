"""Adversarial guard tests for the public citizen chat surface.

These tests cover logic that must hold even when a public browser
tries to claim system/auth/profile authority, plus the India-first
fixes from the 26 Dec 2026 code analysis. They avoid importing the
full graph/server where possible so they stay fast and key-free.
"""

import os

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agent.nodes.appointment_book import _slots_were_offered
from agent.nodes.complaint import complaint
from agent.nodes.utils import api_base


def test_api_base_defaults_to_local_8080(monkeypatch):
    monkeypatch.delenv("GOV_API_BASE_URL", raising=False)
    monkeypatch.delenv("PORT", raising=False)
    assert api_base() == "http://127.0.0.1:8080"


def test_api_base_uses_render_port(monkeypatch):
    monkeypatch.delenv("GOV_API_BASE_URL", raising=False)
    monkeypatch.setenv("PORT", "10000")
    assert api_base() == "http://127.0.0.1:10000"


def test_api_base_env_override_wins_and_trims_slash(monkeypatch):
    monkeypatch.setenv("GOV_API_BASE_URL", "https://api.example.in/")
    monkeypatch.setenv("PORT", "10000")
    assert api_base() == "https://api.example.in"


def test_hindi_slot_offer_is_detected():
    messages = [
        HumanMessage(content="appointment chahiye"),
        AIMessage(content="Ye vikalp hain. Kaun sa vikalp chunenge? विकल्प चुनिए।"),
    ]
    assert _slots_were_offered(messages) is True


def test_english_slot_offer_still_detected():
    messages = [AIMessage(content="Here are the options. Which option do you prefer?")]
    assert _slots_were_offered(messages) is True


def test_no_slot_offer_no_false_positive():
    messages = [AIMessage(content="Namaste, main SevaSarthi hoon.")]
    assert _slots_were_offered(messages) is False


@pytest.mark.parametrize("language", ["en", "hi"])
def test_complaint_never_invents_reference_number(language):
    result = complaint(
        {
            "language": language,
            "messages": [HumanMessage(content="meri shikayat hai")],
            "completed_intents": [],
        }
    )
    text = result["messages"][0].content
    if language == "en":
        assert "cannot file an official complaint or give a reference number" in text
    else:
        assert "आधिकारिक शिकायत दर्ज नहीं कर सकता" in text
        assert "संदर्भ संख्या भी नहीं दे सकता" in text
    assert "3 business days" not in text
    assert "तीन कार्य दिवस" not in text


def test_no_turkish_remnants_in_agent_prompts():
    banned = ["sekiz", "sen robot", "lira", "kizgin", "yasadiginiz", "+90500",
              "kadikoy", "uskudar", "soyad", "bulunamadi", "anlayamadim"]
    root = os.path.join(os.path.dirname(__file__), "..", "agent")
    offenders = []
    for dirpath, _dirs, files in os.walk(root):
        if "__pycache__" in dirpath:
            continue
        for name in files:
            if name.endswith(".py"):
                text = open(os.path.join(dirpath, name), encoding="utf-8").read().lower()
                for word in banned:
                    if word in text:
                        offenders.append(f"{name}:{word}")
    assert offenders == []
