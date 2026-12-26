# Test Results
Date: 26 December 2026, local stage only. No push, no deploy.
- Python compile: PASS, `python3 -m compileall -q agent api dashboard rag tests`.
- Citizen page static checks: PASS, language selector, hi-IN/en-IN, 5 shortcuts, mic, speech synthesis, demo disclaimer, aria-live, maxlength, SSE parsing, history slice.
- Endpoint contract inspection: PASS by code reading, POST /v1/chat/completions SSE, validation 422, rate guard 429.
- Live endpoint test: NOT RUN in this stage, citizen page is local and not deployed; earlier backend health was verified live on 26 Dec.
- Existing pytest suite: BLOCKED locally, `python3 -m pytest` failed because pytest is not installed in this environment; FastAPI dependencies also absent locally. No pass claim made.
- Adversarial checks by inspection: empty user message rejected, history over 40 rejected, content over 4000 rejected, unknown role rejected, 20/min/IP chat guard. Prompt-injection live test pending Gazal QA after deploy approval.
- Voice: NOT verified on real devices/browsers in this stage. Browser support varies; text fallback present.

## Citizen frontend v2 (26 Dec 2026, local only, no push/deploy)
- npm install: PASS, 133 packages (plus @types/node fix for vite.config.ts type-check).
- npm run build (tsc strict + vite build): PASS. dist/index.html 0.60 kB, CSS 8.80 kB (gzip 2.60 kB), JS 160.32 kB (gzip 52.22 kB).
- Preview smoke test: PASS, `npm run preview` served built page HTTP 200 with correct title/assets at http://localhost:4173/.
- Python compile after minimal CORS edit: PASS, `python3 -m compileall -q agent api dashboard rag tests`.
- Static checks: PASS by inspection/grep — full EN/HI UI strings, hi-IN/en-IN speech, 5 shortcuts with Lucide icons, SSE delta parsing, abort/stop, editable mic transcript, TTS toggle/stop, demo disclaimer, aria-label/aria-live/aria-pressed, 48px+ targets (min-h-touch, 52px composer controls), Devanagari font stack, maxlength 2000.
- Forbidden-term grep in new frontend/design docs/server.py: zero hits.
- NOT RUN: live chat against backend (needs backend running with OpenAI key), real-device voice, Playwright/Lighthouse/axe (not installed in this stage), pytest suite (deps absent locally, as before). No pass claimed for these.

## Brutal jury cycle 26 Dec 2026 (local only)
- npm run build after fixes: PASS, JS 163.10 kB (gzip 53.25 kB), CSS gzip 2.87 kB.
- npm test (vitest): PASS, 10/10 unit tests — SSE parser, buffer split, Hindi/English key parity, 5 shortcuts, speech langs, demo warning, speech cleaning.
- Preview smoke: PASS, HTTP 200 page/title, favicon 200, manifest 200.
- Python compile: PASS, agent/api/dashboard/rag/tests.
- Contrast computed: navy/ivory 13.87, goldsoft/navy 10.15, dark/gold 7.17, muted/ivory 5.25, white/navy 15.63 — all above 4.5.
- Forbidden-term grep in changed areas: zero hits.
- NOT RUN: live chat (backend key/deploy), real-device voice, Playwright/Lighthouse/axe (browser download not done this cycle), pytest (deps absent). No pass claimed.

## Self-harness loop cycle 3 (26 Dec 2026 night, local only)
- Whole-repo line-by-line analysis first: docs/CODE_ANALYSIS.md
  (agent, api, dashboard, rag, tests, data, docs, frontend).
  Every-word rule: wording changes deliberate and justified there.
- Playwright E2E: PASS 24/24 (12 cases x mobile Pixel 7 + desktop
  Chrome, mock SSE backend via route interception): load/demo/
  overflow, chat round trip, XSS renders as text, empty message,
  Hindi toggle keeps conversation, shortcut request, 429 retry,
  500 retry, keyboard Enter, axe, touch targets >=44px, long word.
  Browser: chrome-headless-shell via PLAYWRIGHT_CHROMIUM_PATH
  (Playwright CDN download failed in this environment).
- Axe accessibility: PASS, no critical/serious violations, both
  viewports (inside E2E above).
- Lighthouse mobile (local preview): performance 100,
  accessibility 100, best-practices 100, SEO 91 before robots.txt;
  LCP 0.8s, CLS 0, TBT 10ms. robots.txt added after; SEO re-run
  pending, no new score claimed.
- pytest subset in venv: PASS 59/59 (test_schemas, test_aadhaar,
  test_edge_cases, new test_citizen_guard 9 tests). Two pre-existing
  failures found and fixed first: all-same-digit Aadhaar error
  reason, "aakhri" last-digits extraction.
- Full pytest suite: NOT RUN. test_language_detection needs
  elevenlabs package; other modules need full deps/keys. No claim.
- Knowledge benchmark defined: docs/KNOWLEDGE_BENCHMARK.md,
  22 cases. Not run against live agent; no accuracy score claimed.
- Screenshots: docs/screenshots/citizen-mobile.png,
  citizen-desktop.png from local preview.
- NOT RUN: live chat, real-device voice, live adversarial tests.

## Cycles 4-7 (26 Dec 2026)
- Dashboard/RAG compile + stubbed insights/embed tests PASS.
- Agent lazy-LLM/graph fake-LLM invoke PASS; subset 63 passed/46 skipped/4 pre-existing fails before test fixes.
- Full tests key-free: 194 passed, 49 skipped, 2 warnings.
- PII/citation/logging/aadhaar: 65 passed (32 new).

## Cycle 9 auth (26 Dec 2026, local only, no push/deploy)
- Citizen_id endpoints (applications/appointments/documents incl.
  cancel + single application lookup): trusted-secret header
  required when TRUSTED_CLIENT_SECRET set; explicit
  SEVASARTHI_DEMO_MODE=true only when unset; else 403. Erasure
  ignores demo mode. /services + slots stay public. Agent nodes
  send the header server-side.
- Twilio webhook: X-Twilio-Signature validated (HMAC-SHA1, stdlib)
  when present; TWILIO_REQUIRE_SIGNATURE=true fails closed on
  missing signature/token. Raw last4/DOB/father and full phone
  numbers no longer logged.
- Dashboard: DASHBOARD_PASSWORD gate when set; visible warning
  when unset. Compile-checked only; not run in Streamlit here.
- pytest (venv /tmp/seva-venv, key-free): new
  tests/test_authz_cycle9.py 13 tests; targeted
  authz+services+handoff+auth 72 passed; full suite 244 passed,
  49 skipped, 2 warnings.
- compileall agent/api/dashboard/rag/tests: PASS.
- NOT RUN: live deploy, real Twilio/ElevenLabs signed webhook,
  Streamlit login in browser. Production OTP/ownership-token auth
  is design only (docs/AUTH_DESIGN.md), not implemented.

## Cycle 11 — dashboard honest metrics + static frontend drift (26 Dec 2026)
- New dashboard/metrics.py: format_rate always shows % with
  n/denominator, zero denominator is "N/A (0/0, no data)" not 0%;
  count_auth_outcomes excludes handoff ('transferred') rows from the
  auth denominator in app, health and insights (previously insights
  diluted the failure rate and showed 0% with no auth data).
- dashboard/app.py (below the concurrent login gate, untouched):
  every rate shows n/denominator (overview, auth, language table,
  knowledge low-score, health anomalies/thresholds, tool chains);
  intent share + timed-n columns; averages captioned with sample n;
  "Resolution Rate" renamed "Not-Escalated Rate" with definition
  caption; demo/fictional-seed + sample-size caption on every page,
  auth rows labelled all-time/not date-filtered; empty states name
  sample size 0 and the empty-vs-unreadable-DB ambiguity; "all
  systems healthy"/"no gaps"/"no recommendations" softened to
  sample-scoped statements.
- dashboard/insights.py: LLM summary carries n/denominator, sample
  and demo/seed note, missing-column guards, dead datetime import
  removed.
- frontend/index.html synced to frontend-app: language change keeps
  conversation and translates UI/disclaimer/shortcut labels (strings
  copied from frontend-app/src/i18n.ts), 60s timeout over fetch+stream,
  offline check, retry button, empty stream = error + retry (not
  stored as assistant reply), aria-live off on chat, IME-safe Enter,
  reduced-motion scroll, new conversation id on New chat. Still
  same-origin relative /v1/chat/completions, no external requests.
  frontend/README.md records fallback status + remaining drift.
- Tests: py_compile dashboard/app.py+insights.py+metrics.py PASS;
  pytest tests/test_dashboard_metrics.py (5 new) +
  tests/test_citizen_guard.py PASS 14/14 in /tmp/seva-venv;
  node --check on extracted static-page JS PASS; grep parity checks
  (disclaimer/timeout/offline/shortcut strings present in both
  frontends, relative fetch, no external URLs, no greet-on-language-
  change, no "Resolution Rate"/"All systems healthy" labels) PASS.
- NOT RUN: Streamlit/pandas runtime render — pandas/streamlit absent
  from venv and pip install failed (disk full, /tmp 95%); dashboard
  table code verified by compile + review only. Live chat/voice and
  browser check of /citizen not run. No pass claimed for these.

## Cycle 10 knowledge (26 Dec 2026, local only, no push/deploy)
- Working-hours single truth: canonical demo Mon-Fri 09:00-17:00 in
  data/canonical_facts.json, status unverified_demo, no official
  source claimed. KB 6 files aligned from 10:00 with unverified
  notes; guest FAQ marked unverified; mock/roadmap 8AM->9AM;
  Bengaluru seed 08:00-16:00 kept as named exception. Conflict table
  and justification: docs/KNOWLEDGE_BENCHMARK.md cycle 10.
- Golden offline eval: tests/test_golden_eval.py PASS 90/90
  (76 parametrized Hindi/Hinglish/English cases: service/document
  keywords, slot selection, guest FAQ routing, citation gate, PII,
  complaint honesty; plus canonical-hours and citation-audit
  invariants). Deterministic parts only, no LLM calls; live-agent
  benchmark still NOT RUN, no accuracy score claimed.
- Citation audit: python3 scripts/citation_audit.py PASS, wrote
  docs/CITATION_AUDIT.md — 40 files, 0 source metadata, 0 date
  metadata, 18 portal URL/domain mentions, 58 fee amount claims in
  10 files, 58/58 unverified, 2 word-only fee lines.
- Relevant existing: test_pii_citation + test_handoff PASS with
  golden (132 passed combined run before final suite run).
- Wider suite (venv, excluding live-key modules
  test_language_detection, test_agent_connection,
  test_intent_detection): PASS 358 passed, 46 skipped, 2 warnings.
  Earlier 5 failures/24 errors in that run were missing venv deps
  (openai etc.), resolved by installing deps in the venv only.
- NOT RUN: live agent/voice/RAG accuracy, official-source
  verification of any fee or hours (Khushboo audit pending).

## Cycles 13-14 — deep scan + citation gate wiring (26 Dec 2026, local only, no push/deploy)
- Rules first: FINAL_JURY_REPORT tail (82/100, 12 cycles), BUG_REGISTER,
  CODE_ANALYSIS headings/top findings, GitHub research report read
  before edits. FINAL_JURY_REPORT not updated this cycle, per task.
- Cycle 13 scan (every source file agent/api/dashboard/rag/scripts/
  frontend-app/src/frontend): AST unused-import + unreferenced-def
  scan, TODO/FIXME grep (zero real hits), secret-pattern grep (fake
  test keys only, no real secrets), hardcoded URL check (CORS
  allowlist + api_base env only), broad-except/print inventory.
  Remaining "dead" scan hits verified as decorated FastAPI routes/
  middleware/startup handlers, not dead code.
- Cycle 13 fixes: faq/intent/escalate outage honesty (BUG-25),
  handoff packet + session-id PII (BUG-26), fictional queue removed
  (BUG-27), identity/Turkish/raw-log/dead-code leftovers (BUG-28).
- Cycle 14 adaptation (own code, pattern only from research report
  ranked item 1: code validates figures, LLM only words them):
  citation gate wired into faq_answer (BUG-29). Blocked answers get
  an unverified-figure reply in Hindi/English and
  tool_chain_triggered=faq->citation_gate_blocked for analytics.
  Stated limit: digit claims only; TTS number-words are not checked,
  so this is not proof every spoken figure is grounded.
- Tests: new tests/test_cycles13_14.py 10 tests (stubbed LLM/RAG, no
  keys/network). Targeted cycles13_14+handoff+pii_citation+golden:
  142 passed (132 baseline before edits + 10 new). Wider key-free
  suite (excluding live-key test_language_detection,
  test_agent_connection, test_intent_detection): 368 passed,
  46 skipped, 2 warnings. compileall agent/api/dashboard/rag/tests/
  scripts: PASS.
- NOT RUN: live chat/voice/RAG (keys/deploy blocked as before),
  frontend build/E2E this cycle (no frontend files changed),
  Streamlit render. No pass claimed for these.

## Cycle 15 — Vitest/Playwright split + frontend perf/a11y (26 Dec 2026, local only, no push/deploy)
- Bug reproduced first: bare `npm test` collected
  `e2e/citizen.spec.ts` under Vitest and failed the suite
  (20 unit tests passed, 1 suite failed: "Playwright Test did not
  expect test() to be called here").
- Fix: new `frontend-app/vitest.config.ts` — include
  `src/**/*.test.{ts,tsx}`, exclude `e2e/**`, `node_modules/**`,
  `dist/**`. Playwright specs run only via `npm run test:e2e`.
- Perf fixes: streamed replies coalesced to one render per
  animation frame (was a full bubble-list repaint per word);
  streaming updates no longer force-scroll when the citizen has
  scrolled up (new turns still scroll; reduced-motion respected);
  composer auto-grows to a 130px cap; `AbortSignal.any` fallback
  replaced with manual abort linking so the 60s timeout also works
  in older browsers; reader cancelled on stream error; TextDecoder
  tail flushed so a Devanagari character split across chunks is
  not lost; TTS chunks capped at 180 chars on word boundaries.
- A11y fixes: final answer announced once via an sr-only polite
  live region (streamed tokens stay silent); each bubble carries
  a localised sr-only speaker label ("You:" / "आप:", "SevaSarthi:")
  and its own `lang` attribute, so earlier bubbles keep correct
  pronunciation after a language toggle; conversation is
  `role="log"`; skip-link target is focusable (`tabIndex={-1}`);
  focus ring is now navy + gold (gold alone was weak on ivory,
  navy alone weak on the navy header) with a forced-colors rule;
  composer and BYOK inputs are 16px (no iOS focus zoom); BYOK input
  is `aria-describedby` its warning and saved-state text.
- Tests: `npm test` PASS 24/24 in 3 files (byok 10, sse/i18n/speech
  11 incl. new long-utterance cap, new api.test.ts 3: 429 mapping,
  caller-abort linking, SSE round trip). `npm run build` PASS
  (tsc strict + vite): JS 167.99 kB (gzip 55.00 kB), CSS 10.20 kB
  (gzip 2.94 kB), index.html 1.27 kB (gzip 0.59 kB).
- Playwright E2E PASS 28/28 (14 cases x mobile Pixel 7 + desktop
  Chrome, mock SSE backend, chrome-headless-shell via
  PLAYWRIGHT_CHROMIUM_PATH), incl. axe no critical/serious and two
  new cases: BYOK key masked in UI, sent as `X-User-Api-Key` header
  only (absent from body), clearable; final-answer live region +
  speaker label + per-bubble lang after Hindi toggle. Reply
  assertions are scoped to the conversation log because the sr-only
  live region repeats the final answer.
- NOT RUN: Lighthouse re-run, real-device voice/screen reader,
  live chat against a keyed backend. No score claimed for these.
  Known remaining gaps, not fixed this cycle: manifest has only an
  SVG icon (no 192/512 PNG install icons); named fonts (Hind/
  Poppins) are not loaded, so system/Devanagari fallback renders —
  deliberate, no external font request.

## Cycle 16 — demo readiness + README accuracy (26 Dec 2026, local only)
- New `docs/DEMO_SCRIPT.md`: honest opening line, preflight
  (backend :8080, `VITE_DEV_BACKEND_URL` for the Vite proxy whose
  default target is :8000, static `/citizen` fallback, warm-up),
  env table for what each variable changes in the demo
  (`OPENAI_API_KEY`, `TRUSTED_CLIENT_SECRET` /
  `SEVASARTHI_DEMO_MODE`, `DASHBOARD_PASSWORD`, Pinecone,
  ElevenLabs), 5-minute Hindi/English flow using only real
  features (shortcuts, Hindi toggle keeping conversation, identity
  ask, editable mic transcript, voice reply/stop, BYOK masked +
  warning + clear, dashboard n/denominator), 10-minute extras,
  screenshot checklist (2 existing captures + 8 to capture, no
  real Aadhaar/OTP/key in frame), honest limitations, jury Q&A.
  AI reply wording is never promised verbatim.
- README deep scan vs code; minimal corrections only where code
  contradicted it: 11 nodes -> 10 (intent + 9 service; there is no
  service_router step); 11 test files -> 17, with frontend
  test/build/e2e commands and a pointer to this file instead of
  the stale "full suite not re-verified" note; env list completed
  (`CITIZEN_FRONTEND_ORIGINS`, `TRUSTED_CLIENT_SECRET`,
  `TRUST_PROXY_HEADERS`, `SEVASARTHI_DEMO_MODE`,
  `TWILIO_REQUIRE_SIGNATURE`, `TWILIO_WEBHOOK_URL`,
  `DASHBOARD_PASSWORD`) with fail-closed/dashboard-gate behaviour
  and "BYOK needs no env var"; BYOK citizen-chat row added;
  human handoff qualified (real transfer only when configured);
  Level 2 backup model qualified (not set by the deploy script);
  RAG grounding qualified (only when Pinecone is configured,
  relevance threshold); "full conversation" -> conversation
  history sent; dashboard "learn and improve" loop -> manual
  quality review; GPT-4o-mini Level 1 fallback named; quickstart
  keys scoped (browser demo needs OpenAI or BYOK only); frontend
  dev-proxy port instruction fixed; Render step now names
  `TRUSTED_CLIENT_SECRET` + `DASHBOARD_PASSWORD` and drops the
  incorrect "backend will not start" claim; honest limits gained
  human-transfer, backup-model, unverified fees/hours and BYOK
  scope; demo-script link added.
- Verified while scanning: 23 seed citizens / 26 applications,
  9 dashboard pages, all README local links exist.
- NOT DONE: screenshots beyond the existing two were listed, not
  captured; no push, no deploy; `docs/FINAL_JURY_REPORT.md`
  untouched, as instructed.

## Cycles 19-20 — slot-filling/handoff packet + docs accuracy (26 Dec 2026, local only)
- Cycle 19 analysis: appointment already asked service type and
  listed slots; document already asked document type. Gaps found:
  complaint had no slot-filling at all (bare "shikayat hai" was
  noted+completed with no description/category); unclear
  appointment slot replies silently re-listed the same slots;
  slot matching was substring-based ("do" inside "don't", "2"
  inside a year could book an unpicked slot); service/document
  detection used only the current language's keywords; a profile
  without citizen_id still called the API with None; escalation
  handoff packet carried only session/reason/language/summary and
  a rejected packet looked like success.
- Fixes: complaint asks once, deterministically, Hindi/English,
  for what happened + which service/office (honest demo limit
  stated before collecting details), not completed until the
  reply; a citizen who does not elaborate is not looped.
  Appointment unclear selection gets a plain "could not tell
  which option, say option 1, 2 or 3" re-ask (Hindi/English);
  slot keywords match on word boundaries. Service/document
  detection checks both Hindi and English keyword sets.
  Appointment/document ask for verification when citizen_id is
  missing. Handoff packet adds current_intent, completed_intents
  and authenticated flag (no citizen_id; summary still length-only
  in logs/storage), old callers keep working via defaults, and
  _log_handoff returns/logs rejection instead of swallowing it.
- Cycle 20 docs deep scan (ARCHITECTURE/API_CONTRACTS/
  INTEGRATION_MAP vs code): ARCHITECTURE claimed a service_router
  graph step (code: 10 nodes, intent_classify + 9 service, no
  router step), FastAPI+SQLite (prod PostgreSQL, SQLite local
  default), nodes calling the DB by httpx (they call the service
  API), and presented the ElevenLabs workflow as live (keys
  absent, unverified). All corrected minimally; auth gates
  (X-SevaSarthi-Trusted, demo-mode 403, erasure stricter, open
  endpoints, no credential issued), BYOK (X-User-Api-Key,
  request-only, no model/base URL) and the citation gate (digit
  claims only, word-numbers unchecked, KB metadata absent) now
  stated with limits in all three docs. API_CONTRACTS names the
  gated vs open endpoints and the handoff packet/response
  (transferred: false, no queue). DECISION_LOG gained the missing
  BYOK, auth-gate and citation-gate decisions plus cycle 19.
- Tests: new tests/test_cycles19_20.py 18 tests (complaint slots
  en/hi/ask-once/fill, unclear slot re-ask, don't/year false
  selection, cross-language detection, citizen_id guard, handoff
  packet + rejection + defaults, docs no-overclaim guards).
  Targeted cycles19-20+core+handoff+citizen_guard+golden:
  185 passed, 46 skipped. Full suite at this checkpoint:
  433 passed, 49 skipped, 2 warnings (key-free, /tmp/seva-venv);
  compileall agent/api PASS. Note: later full-suite runs in the
  shared tree include concurrent cycles 21-22 work-in-progress
  files/failures outside this cycle's scope.
- NOT RUN: live chat/voice, real ElevenLabs/Pinecone, deploy.
  No push, no deploy; FINAL_JURY_REPORT untouched.

## Cycles 21-22 — grounded pack + OWASP/CI/resilience/eval (26 Dec 2026)
- Cycle 21: new `data/grounded_pack.json` (passport / driving
  licence / birth certificate; official URLs + accessed 2026-12-26
  per fact, from expert research report sections 9-10) and
  `agent/tools/grounded_pack.py`. Passport fee CONFLICT flagged as
  data (Rs 2,500 feeDocument vs Rs 1,500 RPO Lucknow advisory, both
  official): product rule `must_not_present_uncertain_fee_as_final`.
  Birth facts marked secondary; no national late fee quoted.
  Cite-or-refuse wording in Hindi/English in the pack.
- Wiring: `faq_answer` prefers pack context + pack sources for the
  3 services; a numeric passport-fee answer is replaced by the
  deterministic conflict reply (Hindi/English,
  `faq->grounded_pack_conflict`) even if the citation gate found the
  value in a source. Digit claims only — same stated limit as the
  gate. One cycle-14 test moved from passport to driving-licence
  fee, since a supported passport fee must no longer be spoken.
- Cycle 22: `docs/SECURITY_OWASP.md` (LLM01/02/06/09/10 mapped to
  actual controls with gaps), `.github/workflows/ci.yml` (pytest
  key-free + Vitest + build + Playwright mock-SSE smoke, no
  secrets referenced), `docs/DEMO_RESILIENCE.md` +
  `docker-compose.yml` (backend/dashboard + profiled Ollama staged
  but honestly not wired into `get_llm()`), `docs/EVAL_TABLE.md`
  (real counts only: golden 90/90, citation audit 40 files /
  58-of-58 fee claims unverified, Vitest 24/24, Playwright 28/28).
- Tests: new `tests/test_cycles21_22.py` 12 tests (pack shape,
  conflict flag, cite-or-refuse hi/en, faq conflict replacement
  hi/en, DL supported/invented fee, CI/compose/docs guards).
  Targeted cycles21-22+13-14+golden+pii_citation: 144 passed.
  Wider key-free suite (excluding live-key test_language_detection,
  test_agent_connection, test_intent_detection): 437 passed,
  46 skipped, 2 warnings — the 2 failures noted by cycles 19-20
  during concurrent editing no longer reproduce.
  CI/compose YAML + pack JSON parse: PASS.
- NOT RUN: GitHub Actions itself (workflow added locally, runs on
  push), docker compose up (YAML validated only), live
  chat/voice/RAG, Ollama fallback (not wired). FINAL_JURY_REPORT
  untouched.

## Cycle 17 — adversarial offline tests (26 Dec 2026, local only)
- New tests/test_adversarial_cycle17.py (39 tests) + frontend-app/
  src/adversarial.test.ts (30 tests), written red first: 17 Python
  and 2 frontend failures reproduced real defects before fixes.
- Prompt-injection routing holds: public system messages stripped
  anywhere in history, [NODE:...]/Citizen-ID text in a user message
  and forged assistant history set no workflow/auth/profile state,
  intent classifier accepts only an exact valid intent (injected
  output -> faq) and never sees client system text, FAQ injection
  stays a HumanMessage separate from the system prompt. Known
  limit, unchanged: stateless assistant history is passed to the
  LLM, so a forged history can still influence wording — it cannot
  become server-side auth state.
- Defects fixed (BUG-30..33): BYOK key in message body redacted
  before graph/LLM/reply; FAQ rag_query and server analytics
  redacted before DB persistence; quoted/JSON/Bearer key, dotted
  Aadhaar, single-digit/word DOB redaction; logging filter
  non-string args; 256 KiB body cap (413) + 64k total history
  chars; lock-guarded rate guard with idle-IP sweep (concurrent
  unit: 50 threads, exactly 20 allowed; duplicates count, no
  idempotency key — frontend busy-guard prevents double send);
  frontend SSE buffer/answer caps, malformed-line survival, CRLF/
  BOM/no-space/split-Devanagari handling; static page parity.
- Tests: adversarial Python 39/39, wider key-free suite 437
  passed, 46 skipped, 2 warnings (live-key modules excluded as
  before); npm test 54/54 in 4 files; Playwright 28/28 (mobile +
  desktop, mock SSE, axe); node --check on static-page JS PASS;
  compileall PASS.
- NOT RUN: live adversarial against a deployed/keyed backend,
  real-device voice/screen reader. No pass claimed for these.

## Cycle 18 — PWA icons, font decision, Lighthouse (26 Dec 2026)
- scripts/generate_icons.py (Pillow, offline, favicon motif):
  icon-192.png (192x192, 8,481 B), icon-512.png (512x512,
  23,652 B), icon-maskable-512.png (512x512 full-bleed, motif in
  80% safe zone, 14,048 B) in frontend-app/public; visually
  inspected. Manifest lists all three PNGs + SVG; index.html adds
  PNG icon + apple-touch-icon links. Build copies them to dist;
  preview served icon-192 200 and the updated manifest.
- Font decision documented in docs/FONT_DECISION.md: no webfont
  download, system stack only; never-loaded Hind/Poppins names
  removed from styles.css/tailwind config. Measured self-host
  cost: Noto Sans Devanagari subset woff2 57 KB per weight
  (~114 KB Regular+Bold vs ~55 KB gzip total JS), Android already
  ships the font; no font binary or licence added to the repo.
- Lighthouse rerun feasible offline (cached lighthouse 13.9.1 +
  chrome-headless-shell) against vite preview of the fresh build:
  performance 100, accessibility 100, best-practices 100, SEO 100
  (mobile default). Local preview only — not a deployed-URL score.
- Build PASS: JS 168.13 kB (gzip 55.05 kB), CSS 10.19 kB (gzip
  2.94 kB), index.html 1.42 kB (gzip 0.63 kB).
- NOT DONE: no push, no deploy in these cycles (parent task said
  Praveen approved push/deploy ASAP and to finish/report; the
  push itself was not part of this subagent task). Jury report
  untouched, as instructed. Score remains 84/100, 18 cycles run.
