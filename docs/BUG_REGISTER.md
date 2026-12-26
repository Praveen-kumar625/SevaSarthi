# Bug Register
| ID | Severity | Finding | Status |
|---|---|---|---|
| BUG-01 | High | Citizen page not deployed yet, public cannot use it | BLOCKED on Praveen review/push approval |
| BUG-02 | High | ElevenLabs voice unproven, keys/agent absent | BLOCKED |
| BUG-03 | Medium | Pinecone RAG unproven, key absent | BLOCKED |
| BUG-04 | Medium | Full pytest suite not run locally | FIXED locally cycle 6: 194 passed, 49 skipped key-free |
| BUG-05 | Medium | Knowledge base official-source audit pending | OPEN, Khushboo due 10 Jan |
| BUG-06 | Medium | Rate guard in-memory only, resets on restart | ACCEPTED for demo, monitor |
| BUG-07 | Low | README free-tier DB line was outdated | FIXED locally |
| BUG-08 | Critical | Public client could send system-role messages and auth/profile claims to chat endpoint | FIXED locally 26 Dec: untrusted callers stripped/ignored, trusted secret header gate |
| BUG-09 | Medium | Extra body logged, possible citizen PII in logs | FIXED locally: log removed, conversation id sanitised |
| BUG-10 | Medium | Rate guard trusted spoofable X-Forwarded-For | FIXED locally: only with TRUST_PROXY_HEADERS=true |
| BUG-11 | Medium | Language switch deleted conversation; streaming re-announced; IME Enter could send early | FIXED locally in frontend-app |
| BUG-12 | Medium | No chat timeout/retry/offline state; mic start errors uncaught | FIXED locally in frontend-app |
| BUG-13 | High | Live chat, device voice, Playwright/Lighthouse/axe, pytest not run | OPEN/BLOCKED: deploy approval, devices, deps |
| BUG-14 | Critical | Nodes hardcoded localhost:8080, prod same-process API calls fail silently | FIXED locally: api_base() env GOV_API_BASE_URL else 127.0.0.1:$PORT |
| BUG-15 | High | Complaint node promised recorded complaint + reference, zero persistence | FIXED locally: honest demo wording, official channel guidance |
| BUG-16 | High | Hindi slot selection impossible, detection required literal "option" | FIXED locally + test |
| BUG-17 | Medium | Turkish-era prompt examples, lira, +90 transfer number, fictional transfer | FIXED locally in agent prompts; transfer only when OPERATOR_TRANSFER_NUMBER set; tests/fixtures fixed cycle 6 |
| BUG-18 | Medium | FAQ prompt claimed official source and wrong identity name | FIXED locally: demo honesty, SevaSarthi identity |
| BUG-19 | Low | Aadhaar all-same error reason masked; "aakhri" extraction missing | FIXED locally, tests pass |
| BUG-20 | High | service_router reply discarded, workflow routing dead, import-time LLM crash | FIXED locally cycle 5: router unwired, lazy get_llm; workflow authoritative routing BLOCKED on Praveen decision |
| BUG-21 | Critical | DELETE /citizens/{id} erasure unauthenticated, sequential id guessable | FIXED locally: trusted-secret header, fail closed |
| BUG-22 | High | No authorisation on citizen_id service endpoints, Twilio webhook no signature, dashboard no login | FIXED locally cycle 9 (fail-closed trusted-secret gate, demo-mode only when unset; Twilio signature validated, TWILIO_REQUIRE_SIGNATURE=true to fail closed; dashboard password gate when DASHBOARD_PASSWORD set, warning when unset); production identity/ownership token still OPEN, see docs/AUTH_DESIGN.md; needs Praveen env values on deploy |
| BUG-23 | Medium | Dashboard rerun loop, insights None crash, rag embed missing source | FIXED locally cycle 4; auth seed-only OPEN BUG-24 |
| BUG-24 | High | Webhook auth only matches seed citizens; guest FAQ roman-Hindi keywords missing | OPEN: design in docs/AUTH_DESIGN.md, raw last4/DOB + phone logging removed cycle 9; production fix needs OTP/verified identity decision with Praveen |
| BUG-25 | High | FAQ/intent/escalate LLM or Pinecone outage crashed the graph turn (faq search+invoke, intent invoke, escalate invoke unguarded; Pinecone key absent = FAQ path fails) | FIXED locally cycle 13: retrieval/LLM failure returns honest no-information reply, intent defaults to faq, escalate deterministic fallback (no transfer promise when transfer unconfigured); tests/test_cycles13_14.py |
| BUG-26 | High | Escalate operator summary generated then dropped in _log_handoff; session_id was first 20 chars of citizen's first message (raw text as audit identifier); summary logged raw | FIXED locally cycle 13: summary sent in handoff packet, API records length only, random session id, summary_len logging only |
| BUG-27 | Medium | /handoff invented queue_position=3 and transferred=True with no operator queue behind it | FIXED locally cycle 13: transferred=False, queue_position=None, recorded-request wording hi/en; audit event still logged; test_handoff updated |
| BUG-28 | Medium | Scan leftovers: service_router prompt "You are Praveen" (wrong identity, unwired), Turkish example "sonu 901 ile bitiyor" in intent prompt, raw citizen query/profile/request in logs, dead _stream_text_as_chunks, 5 unused imports | FIXED locally cycle 13: SevaSarthi identity, Hindi example, length/field-name logging only, dead helper + unused imports removed; no TODO/FIXME and no real hardcoded secrets found (fake test keys only) |
| BUG-29 | High | Citation gate existed (cycle 7) but was never wired into faq_answer, so invented fees/dates could be spoken unchecked | FIXED locally cycle 14: deterministic check_citations on every FAQ answer vs retrieved chunks (no context = no supported figure); unsupported figure replaced with unverified-figure reply hi/en, tool_chain_triggered=faq->citation_gate_blocked; limit: digit claims only, spoken number-words unchecked |
| BUG-30 | High | Raw FAQ question persisted as ConversationLog.rag_query (Aadhaar/mobile/BYOK key typed in chat stored in DB); BYOK key pasted into message body reached graph/LLM | FIXED locally cycle 17: faq rag_query redacted, server analytics redacts any node's rag_query, redact_api_keys on every message body before graph (auth identifiers untouched); tests/test_adversarial_cycle17.py |
| BUG-31 | Medium | PII redaction gaps: quoted/JSON api_key assignments, bare Bearer token, dot-grouped Aadhaar, single-digit and word-form DOB leaked in logs; logging filter skipped non-string args | FIXED locally cycle 17: patterns extended, filter redacts container/exception args, numbers keep type |
| BUG-32 | Medium | No chat body-size cap (huge JSON parsed before validation); history total up to 160k chars; frontend SSE buffer/answer unbounded; static page coerced non-string SSE content and dropped final unterminated line | FIXED locally cycle 17: 256 KiB Content-Length cap (413, chunked bodies rely on history caps), 64k total history chars, 64 KiB SSE buffer + 32k answer caps in React and static page, static typeof-string + final-line flush |
| BUG-33 | Medium | Rate guard kept one deque per IP forever (unbounded memory) and had no lock for concurrent requests | FIXED locally cycle 17: lock-guarded _rate_guard_allow, idle IPs swept past 1024 entries; still in-memory/per-process (BUG-06) |
| BUG-34 | Low | Manifest had only an SVG icon (no 192/512 PNG install icons); Hind/Poppins named in font stack but never loaded | FIXED locally cycle 18: PNG 192/512 + maskable 512 generated by scripts/generate_icons.py, manifest + apple-touch-icon updated; font names removed, system-stack decision in docs/FONT_DECISION.md |
