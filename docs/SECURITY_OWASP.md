# Security — OWASP LLM Top 10 mapping (cycle 22, 26 Dec 2026)

Scope: controls that exist in this codebase today, mapped to the
OWASP Top 10 for LLM Applications categories named in the expert
research report (section 10, item 6). Every row names the file that
implements the control and the honest Gap that remains. This is a
self-assessment for a demo, not a penetration test or certification.
SevaSarthi is not an official government portal: it deep-links out
to .gov.in portals and must never collect Aadhaar, OTP or payment.

| OWASP | Risk in SevaSarthi | Control in code | Gap |
|---|---|---|---|
| LLM01 Prompt Injection | Citizen text (or RAG chunk) tries to override instructions, reveal the prompt, or force a fake fee | User text travels only as a `HumanMessage`, never merged into the system prompt (`agent/nodes/faq_answer.py`, adversarial test in `tests/test_adversarial_cycle17.py`); client-supplied system text is dropped before the classifier; numeric answers still pass the citation gate and the grounded-pack conflict guard, so an injected fee figure is blocked deterministically | No dedicated injection classifier; a non-numeric injected instruction that the model obeys would not be caught by code. RAG chunks are trusted as retrieved — no chunk-level sanitisation |
| LLM02 Sensitive Information Disclosure | Aadhaar, mobile, PAN, DOB or a BYOK API key typed in chat leaks into logs, analytics or another reply | `agent/tools/pii.py` recognises and masks identifiers; log filter in `agent/logging_config.py` redacts every record; `rag_query` analytics stores `redact_pii(user_query)` only; BYOK key travels in the `X-User-Api-Key` header + a per-request contextvar, never stored, logged, cached or returned (`agent/nodes/utils.py`, `docs/BYOK.md`); identity answers need verification and third-party data is refused in the FAQ prompt; citizen-id endpoints require the trusted-secret header or explicit demo mode, erasure ignores demo mode (`api/services.py`, cycle 9) | Masking is pattern-based: a novel format can slip through. Demo seed data is fictional, but a real deployment still needs production OTP/ownership auth (`docs/AUTH_DESIGN.md`, design only). Dashboard is password-gated only when `DASHBOARD_PASSWORD` is set, with a visible warning otherwise |
| LLM06 Excessive Agency | Agent books/cancels or discloses records beyond what the citizen asked or proved | Actions are fixed LangGraph nodes with typed state, not free-form tool use by the model; appointment/document/status nodes act only on the verified citizen id; Twilio webhook validates `X-Twilio-Signature` (HMAC-SHA1) and fails closed when `TWILIO_REQUIRE_SIGNATURE=true` (`api/twilio_webhook.py`); human handoff transfers only when configured, never fakes a queue or reference number | No per-action confirmation step before a booking/cancel is committed, and no audit log of who approved what. The model still chooses intent routing, so a misroute can reach a service node — mitigated by verification inside nodes, not eliminated |
| LLM09 Misinformation | Invented fees, dates or eligibility spoken as government fact | Citation gate (`agent/tools/citation_gate.py`) blocks digit claims absent from retrieved sources; grounded pack (`data/grounded_pack.json`, cycle 21) is preferred context with official URL + accessed date per fact, cite-or-refuse wording in Hindi/English; passport fee conflict (₹2,500 fee document vs ₹1,500 Lucknow advisory, accessed 2026-12-26) forces a conflict reply instead of a final fee; birth-certificate late fee is never quoted (state rules set it); working hours labelled unverified demo (`data/canonical_facts.json`) | Gate checks digit claims only — numbers spoken as words for TTS ("paanch sau rupaye") are outside its reach. Knowledge-base fee claims remain 58/58 unverified (`docs/CITATION_AUDIT.md`); only the 3 pack services are source-dated. No live-agent accuracy score exists |
| LLM10 Unbounded Consumption | Chat endpoint abused for cost/DoS, oversized history, BYOK key probing | Chat rate guard 20 requests/min/IP with 429 (`agent/server.py`), slowapi limiter present, message content capped at 4000 chars, history and role validation, frontend maxlength 2000 + 60s timeout; BYOK key format validated (10–300 chars, no whitespace) and never echoed in errors | Rate limit is per-IP in-process: no distributed limiter, no per-citizen quota, no cost ceiling/alert on the server key. A shared NAT can throttle genuine citizens together |

## Standing rules (all categories)

- Never collect Aadhaar, OTP or payment; never imply official
  status; deep-link to the official portal named in the citizen's
  notice (Passport Seva, Parivahan/Sarathi, CRS, MP e-Services).
- No secret in the repo, CI or compose file: keys come from the
  environment or the citizen's own BYOK header only.
- A control is claimed only where a file above implements it; every
  Gap row is open work, not a roadmap promise.
