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
    return [fact["text_en"] for fact in service.get("facts", [])]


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
