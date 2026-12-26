# SevaSarthi Brutal Jury Report

Date: 26 December 2026. Local review only. No push, no deploy.
Rule: marks only for evidence seen in code or tests run in this cycle.
No live chat, no real-device voice, no knowledge audit and no deployed
citizen page were available to this jury, so those areas cannot score
as proven.

## Cycle 1 — before fixes

| Category | Marks | Evidence | Why marks were lost |
|---|---:|---|---|
| Problem relevance and citizen impact | 7/10 | Hindi/English citizen chat, 5 service shortcuts, demo warning, no real Aadhaar/OTP ask | No citizen testing, no verified service outcome, demo data only |
| Innovation and differentiation | 5/8 | Voice + text on one LangGraph pipeline, bilingual shortcuts | Browser voice is standard; no proven differentiation yet |
| UX/UI and accessibility | 8/12 | 48px+ targets, aria labels/pressed/live, focus ring, reduced-motion CSS | Streaming region re-announces, language switch silently deletes chat, no skip link, fixed composer lacks safe-area handling, IME Enter can send early |
| Frontend quality | 6/8 | TypeScript strict build passes, JS gzip 52.22 kB, SSE streaming, abort | No timeout/retry/offline state, no favicon/manifest/OG, named fonts are not loaded, unbounded bubble list |
| Backend and architecture | 6/10 | FastAPI + LangGraph, validation, rate guard, circuit breaker, shared DB | In-memory rate guard, spoofable forwarded-for, error text sometimes Hindi in English mode |
| AI intelligence and correctness | 7/15 | 11-node agent, prompts, RAG design, honest demo limits | Knowledge base not audited against official sources, Pinecone absent, no accuracy benchmark run |
| Voice capability | 6/10 | hi-IN/en-IN recognition, editable transcript, TTS toggle/stop | No real-device test, mic start errors uncaught, long/markdown text spoken raw, ElevenLabs absent |
| Integration and functional completeness | 6/10 | Same SSE contract for text/voice, dashboard logs design, CORS env origins | Citizen page not deployed, live end-to-end chat not run in this cycle |
| Security and reliability | 3/7 | CORS allowlist, security headers, input caps, rate guard | CRITICAL: public client could send system-role messages and auth/citizen-profile claims; extra body logged; CORS headers wildcard |
| Testing and engineering quality | 2/5 | Build and compile pass, docs exist | No unit/E2E/a11y/Lighthouse/pytest evidence in this cycle |
| Demonstration and presentation | 3/5 | Strong README, team explainer, design prompts | No live citizen demo, deck, screenshots or demo video verified |
| **Total** | **59/100** |  | **Not 10/10. Not close yet.** |

### Biggest weakness first
The public chat endpoint trusted client-supplied system messages and
authentication/profile claims. That is a citizen-safety and security
defect, so it is fixed before any cosmetic work.

## Cycle 2 — after feasible local fixes

Fixes applied locally: public system/auth/profile claims stripped and
ignored unless a trusted secret header matches; extra-body logging
removed; conversation id sanitised; forwarded-for trusted only behind
a controlled proxy flag; CORS headers narrowed; Permissions-Policy and
no-referrer added; language-aware backend errors. Frontend: language
switch keeps the conversation, streaming no longer re-announces,
skip link, safe-area composer, 100dvh, overflow guards, IME-safe
Enter, 60-second timeout, retry button, offline state, mic start
error handling, markdown-free sentence-wise speech, favicon, manifest,
OG/Twitter meta, noscript message. Static fallback page received the
same meta/safe-area/overflow fixes.

Evidence: build PASS (JS gzip 53.25 kB), 10/10 vitest unit tests PASS,
preview HTTP 200 with favicon/manifest 200, Python compile PASS,
contrast ratios 5.25–15.63 computed, forbidden-term grep zero.

| Category | Cycle 1 | Cycle 2 | Still lost because |
|---|---:|---:|---|
| Problem relevance and citizen impact | 7/10 | 7/10 | No citizen testing or verified outcome |
| Innovation and differentiation | 5/8 | 5/8 | Nothing new proven |
| UX/UI and accessibility | 8/12 | 10/12 | No axe/manual screen-reader or real-device pass |
| Frontend quality | 6/8 | 7/8 | Fonts not self-hosted; no E2E |
| Backend and architecture | 6/10 | 7/10 | In-memory rate guard; trusted-header setup pending in provider |
| AI intelligence and correctness | 7/15 | 7/15 | Knowledge audit + benchmark not done; Pinecone absent |
| Voice capability | 6/10 | 7/10 | No real-device Hindi/English voice proof; ElevenLabs absent |
| Integration and functional completeness | 6/10 | 6/10 | Not deployed; live chat not run |
| Security and reliability | 3/7 | 6/7 | Needs live adversarial test after deploy |
| Testing and engineering quality | 2/5 | 3/5 | Unit tests only; no E2E/Lighthouse/axe/pytest |
| Demonstration and presentation | 3/5 | 3/5 | No live demo/deck/video verified |
| **Total** | **59/100** | **68/100** | **Honest score. Not 10/10.** |

## What blocks a true 95+/100 (10/10)

1. Praveen approval to push/deploy, then live Hindi + English chat
   proof against the real backend and dashboard log verification.
2. Real-device voice tests (Android Chrome at minimum): Hindi mic,
   English mic, denial, silence, stop/interrupt, spoken reply.
3. Khushboo knowledge audit against official sources plus an accuracy
   benchmark; Pinecone key or a documented no-RAG decision.
4. ElevenLabs key/agent + trusted header secret configured, or a
   documented browser-voice-only decision.
5. Playwright E2E, axe, Lighthouse mobile, pytest in a proper
   environment, and live adversarial/prompt-injection tests.
6. Citizen/user testing, EY deck, demo script/video and screenshots
   from the deployed product.

Until those exist, any 95+ or 10/10 claim would be fake. The loop
continues after Praveen sees this cycle and approves the next step.

## Cycle 3 — self-harness loop after whole-repo analysis

Praveen's rule applied first: every line analysed, every word
matters. `docs/CODE_ANALYSIS.md` covers agent, api, dashboard, rag,
tests, data, docs and frontend before any code change in this cycle.
Deliberate, justified changes only: `api_base()` fixes prod
same-process API calls (was hardcoded localhost:8080 in 7 nodes);
complaint honesty (no invented reference); Hindi slot detection;
Turkish-era prompt remnants replaced with same-meaning Hindi/Indian
examples; transfer number from env, no fake transfer; FAQ demo
honesty and correct SevaSarthi identity; Aadhaar error/extraction
fixes found by running tests; citizen data-erasure endpoint now
fail-closed behind the trusted secret (was unauthenticated).

Evidence this cycle: Playwright E2E 24/24 PASS (mobile + desktop,
mock SSE), axe no critical/serious, Lighthouse mobile performance
100 / accessibility 100 / best-practices 100 / SEO 91 (pre-robots),
pytest subset 59/59 PASS incl. 9 new guard tests, knowledge
benchmark defined (22 cases, not run), local screenshots saved.

| Category | Cycle 2 | Cycle 3 | Still lost because |
|---|---:|---:|---|
| Problem relevance and citizen impact | 7/10 | 7/10 | No citizen testing or verified outcome |
| Innovation and differentiation | 5/8 | 5/8 | Nothing new proven live |
| UX/UI and accessibility | 10/12 | 11/12 | Axe+Lighthouse pass; no screen-reader/device pass |
| Frontend quality | 7/8 | 8/8 | E2E both viewports, 100 perf/a11y locally |
| Backend and architecture | 7/10 | 8/10 | Prod API-base bug fixed; router/import issues open |
| AI intelligence and correctness | 7/15 | 8/15 | Benchmark defined, honesty fixes; KB unverified, Pinecone absent |
| Voice capability | 7/10 | 7/10 | No real-device proof; ElevenLabs absent |
| Integration and functional completeness | 6/10 | 7/10 | Mock-SSE E2E proof; not deployed, live chat not run |
| Security and reliability | 6/7 | 6/7 | XSS/guard tests pass; live adversarial pending |
| Testing and engineering quality | 3/5 | 4/5 | E2E+axe+Lighthouse+pytest subset; full suite not run |
| Demonstration and presentation | 3/5 | 4/5 | Screenshots + benchmark; no live demo/deck/video |
| **Total** | **68/100** | **75/100** | **Honest score. Not 10/10.** |

Local feasible gains are now largely exhausted. Remaining blockers
to 95+/10 are external: Praveen's push/deploy approval then live
Hindi/English chat proof, real-device voice, Khushboo official
knowledge verification, ElevenLabs/Pinecone keys or documented
decisions, full pytest + live adversarial run, citizen testing,
deck/demo video. The loop resumes the moment those unblock; it
does not stop at 75.

## Cycles 4-7 — loop continuation (har baar improve)

Cycle 4 dashboard/RAG: rerun loop fixed (render then 30s refresh),
insights None crash fixed, RAG embed fail-closed on missing/zero
source before index delete. Compile + stubbed tests pass.
Cycle 5 agent: discarded service_router LLM call unwired (cost,
latency, history pollution removed), lazy get_llm so import/health
work without key, clear error. Workflow-direct routing blocked on
Praveen decision.
Cycle 6 tests: auth/Aadhaar contradiction, fictional isolation,
Turkish fixtures fixed. Full key-free pytest 194 passed, 49 skipped.
Cycle 7 GitHub-pattern adaptation (own code, no copying): PII
recognisers (Aadhaar/PAN/mobile/DOB) wired into log redaction,
citation gate utility + 32 tests, 65/65 targeted pytest pass.

| Category | Cycle 3 | Cycle 7 | Still lost because |
|---|---:|---:|---|
| Problem relevance | 7/10 | 7/10 | No citizen testing |
| Innovation | 5/8 | 6/8 | Citation/PII patterns implemented, not live-proven |
| UX/accessibility | 11/12 | 11/12 | No device/screen-reader pass |
| Frontend | 8/8 | 8/8 | Local proof complete |
| Backend/architecture | 8/10 | 9/10 | Auth design BUG-22/24 open |
| AI correctness | 8/15 | 9/15 | KB official audit pending, Pinecone absent |
| Voice | 7/10 | 7/10 | No device/ElevenLabs proof |
| Integration | 7/10 | 7/10 | Not deployed |
| Security | 6/7 | 7/7 | Local guards+PII+tests; live adversarial pending noted |
| Testing | 4/5 | 5/5 | Full key-free suite + E2E + axe + Lighthouse |
| Demonstration | 4/5 | 4/5 | No live demo/deck/video |
| **Total** | **75/100** | **79/100** | **Honest. Not 10/10.** |

Remaining blockers: push/deploy approval, device voice, Khushboo
knowledge audit, ElevenLabs/Pinecone decisions, BUG-22/24 auth,
citizen testing, deck/demo. Loop continues on feasible items;
100 cycles requested, 7 run so far, no empty cycles.

Cycle 8: roman-Hindi guest FAQ keywords added (shulk, kaam ke
ghante, dastavej, avedan stithi etc.), test_handoff 10/10 PASS.
Score unchanged 79/100 — real improvement, no inflation.
Cycles run: 8 of up to 100 requested. Next feasible: BUG-22/24
auth design, working-hours single truth, static frontend drift.

## Cycles 9-12 — auth, knowledge, dashboard, BYOK (26 Dec 2026 night)

Cycle 9 auth: citizen_id endpoints fail-closed (trusted secret or
explicit demo mode), Twilio HMAC signature validation, dashboard
password gate env, raw PII logging removed, docs/AUTH_DESIGN.md.
Full suite 244 passed, 49 skipped.
Cycle 10 knowledge: working-hours single canonical truth
(data/canonical_facts.json, unverified demo), golden eval 90 tests
Hindi/Hinglish/English deterministic, citation audit real counts
(40 files, 0% source/date metadata, 58/58 fee claims unverified).
Wider suite 358 passed, 46 skipped.
Cycle 11 dashboard/static: every rate shows n/denominator, demo
seed labelled, Resolution renamed Not-Escalated, static frontend
drift synced. 14/14 targeted tests.
Cycle 12 BYOK (Praveen idea): user own OpenAI key, browser
localStorage only, per-request header, contextvar, never
stored/logged/cached/returned, masked UI Hindi/English, clear
button, fallback server key. 32 backend + 20 frontend tests pass.

| Category | Cycle 8 | Cycle 12 | Still lost because |
|---|---:|---:|---|
| Problem relevance | 7/10 | 7/10 | No citizen testing |
| Innovation | 6/8 | 7/8 | BYOK + citation gate, not live-proven |
| UX/accessibility | 11/12 | 11/12 | No device/screen-reader pass |
| Frontend | 8/8 | 8/8 | Local proof complete |
| Backend/architecture | 9/10 | 9/10 | Production OTP auth pending decision |
| AI correctness | 9/15 | 10/15 | Golden eval pass; KB fees 58/58 unverified |
| Voice | 7/10 | 7/10 | No device/ElevenLabs proof |
| Integration | 7/10 | 7/10 | Not deployed |
| Security | 7/7 | 7/7 | Fail-closed auth+BYOK redaction; live adversarial pending |
| Testing | 5/5 | 5/5 | Golden+full suites local |
| Demonstration | 4/5 | 4/5 | No live demo/deck/video |
| **Total** | **79/100** | **82/100** | **Honest. Not 10/10.** |

Cycles run: 12 of up to 100 requested. Deploy consequence: set
TRUSTED_CLIENT_SECRET + DASHBOARD_PASSWORD on deploy or citizen
endpoints/dashboard gate by design. Blockers: push/deploy
approval, device voice, Khushboo official audit, production auth
decision, ElevenLabs/Pinecone decisions, citizen testing, deck.

## Cycles 13-16 — deep scan, citation wiring, frontend, demo
Cycle 13 deep scan fixed BUG-25..28: unguarded FAQ/intent/escalate
LLM crashes, handoff summary dropped + raw-text session id,
invented queue_position/transferred, prompt identity/Turkish
leftover, raw citizen data in logs. Wider suite 368 passed.
Cycle 14 citation gate wired into faq_answer (BUG-29): unsupported
fee/date replaced with unverified reply Hindi/English.
Cycle 15 vitest/e2e separation fixed, perf/a11y improvements,
npm test 24/24, build PASS, Playwright 28/28 incl axe + BYOK e2e.
Cycle 16 docs/DEMO_SCRIPT.md honest demo, README accuracy fixes
(10 nodes, env gates, BYOK, qualified claims).
Score: AI correctness 10->11/15, demonstration 4->5/5.
Total 82 -> 84/100 honest. Cycles run 16 of up to 100.
Blockers unchanged: push/deploy, device voice, Khushboo audit,
production auth decision, keys decisions, citizen testing.

## Cycles 17-22 + ready-to-push (Praveen approved push/deploy)
17 adversarial: 39 py + 30 frontend tests, BUG-30..33 fixed
(PII/BYOK in DB/logs, redaction gaps, body/SSE caps, rate lock).
18 icons PNG, font decision, Lighthouse local 100/100/100/100.
19 slot-filling complaint/appointment, handoff packet context.
20 docs accuracy architecture/contracts/integration/decision log.
21 grounded pack official URLs+date, passport fee conflict flagged
cite-or-refuse, wired into FAQ.
22 OWASP mapping, CI workflow, Docker/Ollama resilience note,
eval table real counts.
Tests: wider key-free 437 passed 46 skipped, npm 54/54,
Playwright 28/28, build PASS. Score 84 -> 86/100 honest
(AI 11->12, security stays 7/7, integration 7->8 CI/docker ready).
Cycles run 22 of up to 100. Push/deploy approved by Praveen;
parent executes GitHub/Render/Cloudflare. Deploy env required:
TRUSTED_CLIENT_SECRET, DASHBOARD_PASSWORD (else fail-closed).
