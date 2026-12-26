# SevaSarthi analysis — tests, knowledge base, docs, frontend

Scope read line by line: `tests/` (all files), `data/knowledge_base/` (all 40 Markdown files + `manifest.json`; every category/language sampled in §3.3 and every file listed in §3.4), `docs/` (all existing files), `frontend/index.html`, `frontend-app/src/` and `frontend-app` configs. `node_modules/`, `dist/` bundles and `package-lock.json` internals were inventoried, not line-read. No existing file was edited; no test suite was run (read-only brief), so "broken" below means broken by internal contradiction, vacuous assertion, or a claim another in-scope file refutes — not a fresh run result.

Snapshot warning: at analysis time (26 Dec 2026 evening IST) `frontend/`, `frontend-app/` and 11 `docs/*.md` files were **untracked** in git, and `frontend-app/test-results/` (Playwright traces, `.last-run.json` = `failed`, 4 failed test ids) existed at first listing and was **deleted during this analysis** by parallel work. Treat every status claim in the untracked docs as a moving local draft, not repo truth.

## 0. Headline findings

1. **The auth test suite contradicts the Aadhaar suite.** Seed citizen Arun's number `123456789012` (`tests/conftest.py:43`, `tests/test_auth.py:23`) is the exact placeholder `tests/test_aadhaar.py:53-56` requires `validate_aadhaar` to reject, yet `tests/test_auth.py:32-42` expects auth with it to succeed — and to report `application_status == "in_review"` although Arun's seeded applications are `additional_docs_needed` + `approved` (`tests/conftest.py:69-74`). At least one side is wrong; nothing in-scope reconciles them.
2. **Turkish-origin leftovers survive in tests** (not in the knowledge base): `Kadikoy/Uskudar Office`, passport fee in "lira" (`tests/test_core_system.py:203,334-336,374,381,461,739,825,1144`), Turkish assertion fallbacks `Soyad`/`bulunamadi`/`ucret`/`Sistem`/`anlayamadim` (`tests/test_auth.py:127,147`, `tests/test_handoff.py:98,114`, `tests/test_edge_cases.py:129`), and a Turkish test citizen "Ayse Celik" (`tests/voice_e2e_test_roadmap.md:15,131`). These assertions pass even if the product still answers in Turkish — they mask regressions instead of catching them.
3. **Knowledge-base fees and procedures carry no sources.** No file cites an official page for any fee; only appointments/passport link portals at all. Several claims look invented or carried over (passport collection by proxy, Eid = 3/4 office-closure days, no-show booking bans, fake `1800-xxx-xxxx` helpline and `support@sevasarthi.gov.in`). Detail in §3.2. `docs/BUG_REGISTER.md:8` and `docs/PROJECT_AUTOPSY.md:21` admit the official-source audit is still pending — so the KB must not be quoted to citizens as verified.
4. **Working-hours truth is four different values**: KB 10:00–17:00 (`data/knowledge_base/appointments/en/working_hours.md:9-13`), seeded offices 09:00–17:00 / 08:00–16:00 (`tests/conftest.py:137-144`), guest-info test expects `09:00` (`tests/test_handoff.py:81,90`), voice roadmap and core mock say 8AM–5PM (`tests/voice_e2e_test_roadmap.md:25`, `tests/test_core_system.py:733`). A citizen can be told any of these depending on path.
5. **Docs overclaim vs the untracked status docs.** Tracked `docs/application_summary.md` claims "<3 seconds", "no hallucination", 231 tests, EN/TR switching (`:37,41,52`); untracked `docs/FINAL_JURY_REPORT.md:62` scores 68/100 and `docs/TEST_RESULTS.md:7,18` says pytest/Playwright were not run — while a Playwright `test-results/` with 4 failures briefly existed. The tracked marketing docs and the local status docs describe different projects.
6. **Two citizen frontends, already drifting.** `frontend/index.html` (static fallback) still deletes the conversation on language change (`:103`), re-announces streaming text to screen readers (`:58,95`), and has no timeout/retry/offline handling — all fixed in `frontend-app/`. `docs/DECISION_LOG.md:6` keeps both; every future fix must be made twice or the fallback silently rots.
7. **Test isolation is fictional.** `tests/conftest.py:6-8` promises per-test transaction rollback; the code only wipes `AuthAuditLog` (`:154-163`). Mutations persist across the session, so e.g. `tests/test_services.py:215-225` deleting citizen 2 (Priya) breaks Priya-dependent auth tests if ordering changes, and appointment/duplicate tests are order-coupled.

## 1. tests/ — per file

Counts: 11 `test_*.py` files, 229 test functions; with parametrization (`test_intent_detection` 1→11 scenarios, `test_language_detection` 1→5) that is 243 collected cases before skips. Live-dependency skips: OpenAI key gates intent classification, FAQ, full-graph and parts of escalate/SSE in `test_core_system.py` (9 `skipif`), ElevenLabs key gates `test_agent_connection.py:69-72`, `test_intent_detection.py:85-88`, `test_language_detection.py:57-60`. An offline run therefore proves much less than the file names suggest.

### tests/__init__.py (2 lines)
Purpose: package marker + author line. No risk.

### tests/eval/__init__.py (3 lines)
Purpose: placeholder for an "automated conversation evaluation framework — implementation in ISSUE-23" (LLM-as-judge, scorecards). Dead: no code, no other in-scope reference to ISSUE-23; a promise, not a framework. Risk: readers assume eval coverage exists.

### tests/conftest.py (174 lines)
Purpose: shared in-memory SQLite (`StaticPool`, `:31-37`), session-scoped seed of 23 citizens / 9 applications / 4 offices (`:42-145`), audit-log wipe per test (`:154-163`), FastAPI `get_db` override installed at import (`:166-174`).
Risks/broken:
- Docstring rollback promise is false (finding 7); only the audit log is cleaned. Appointments/documents/deletions leak between tests.
- Unused imports `hashlib` (`:13`) and `generate_valid_aadhaar` (`:23-25`) — the valid-Aadhaar generator exists but seed numbers are hand-typed, several starting with 1/3/4/6/7/8/9 and including the banned placeholder (finding 1). The `try/except ImportError` fallback to `generate_valid_tc`/`hash_tc` (`:22-25`) is a Turkish-era rename shim: if the import ever breaks, tests silently use the old names.
- `_city` is unpacked and discarded (`:108`): seed cities (New Delhi…Bengaluru) never reach the DB, so any city-based behaviour is untestable here, and the three foreign-named citizens (John Smith/Sarah Johnson/David Williams, `:63-65`) sit in Indian cities with a US phone (`+15551000021`).
- Seed applications are dated 2024-06…2025-03 (`:69-95`) — stale demo data; statuses/offices disagree with `test_auth.py:42` (finding 1) and with the 26-application/6-office live seed claimed in `docs/PROJECT_AUTOPSY.md:15`.
- Importing `api.server.app` and mutating `app.dependency_overrides` at module import (`:28,174`) is global and never restored; any non-test import of conftest hijacks the app DB.

### tests/test_aadhaar.py (135 lines, 23 tests)
Purpose: `validate_aadhaar` / `normalize_aadhaar_input` / `extract_partial_aadhaar` / `mask_aadhaar` unit tests.
Risks: docstring premise "no checksum algorithm" (`:4`) is wrong for real Aadhaar (Verhoeff check digit) and is repeated in `docs/auth_flow.md:99` — the suite enshrines format-only validation, so a mistyped-but-12-digit number passes. `VALID_AADHAAR = "234567890123"` (`:17`) is asserted valid without checksum proof. No tests for leading 0/1 (UIDAI numbers don't start with 0/1), non-string input, or Devanagari digits from Hindi STT. Mask keeps last 4 (`:130`), which conflicts with log masking keeping first 3 + last 4 (see test_logging).

### tests/test_agent_connection.py (89 lines, 9 tests)
Purpose: `AgentConfig.validate()` unit tests + one live ElevenLabs reachability test.
Risks/broken: docstring promises "agent responds to a basic greeting" (`:8`) — no such test exists. Live test (`:79-89`) only fetches the agent and prints its name; skipped unless `ELEVENLABS_API_KEY` is set, but not gated on agent id, so key-without-agent fails rather than skips. `test_default_language` (`:45-48`) asserts against the ambient env var, so it passes whatever the environment says. `test_custom_llm_url_defaults_empty` (`:63-66`) passes `clear=False` and an explicit `""`, proving nothing about defaults. Fake keys are literal strings in file (harmless, but pattern invites real ones).

### tests/test_auth.py (276 lines, 21 tests)
Purpose: `/auth/verify/aadhaar`, `/auth/verify/app-ref`, `/auth/verify/webhook`, progressive guidance, PII-in-response, audit log.
Risks/broken:
- Finding 1: valid-credentials tests (`:32-42,84-93`) use the banned placeholder number and expect `in_review`; as written they contradict conftest seed + aadhaar validator.
- Error-message assertions accept Turkish (`Soyad`, `bulunamadi`, `:127,147`) — regression-masking.
- Distinct errors for wrong-DOB (`:54-62`) vs not-found (`:64-72`) leak which factor failed (enumeration oracle); the suite locks that behaviour in instead of flagging it.
- Webhook test (`:155-163`) accepts `200 or 401` and only checks another citizen's number isn't echoed — it would pass if webhook auth were completely broken or always rejecting.
- No rate-limit/lockout test despite 3-attempt guidance (`:190-197` tests wording only, with a malformed number); no test that attempt counting is server-side rather than client-supplied `attempt_number`.
- Audit hash asserted only as 64 chars and ≠ raw (`:274-275`); unsalted SHA-256 of a 12-digit space is brute-forceable, unremarked here or in docs.

### tests/test_core_system.py (1,409 lines, 104 tests)
Purpose: LangGraph node endings (status/appointment/document/FAQ/complaint/escalate), routing, full-graph flows, SSE proxy, circuit breaker, utilities, state shape. The strongest file in the suite; also the most misleading.
Risks/broken:
- Header claims "Covers EVERY possible product ending… All tests use English" (`:6-7`): Hindi — the product's primary language per docs — is essentially untested except one escalate case (`:947-956`), and intent/FAQ/full-graph classes are skipped without a live OpenAI key (`:99,720,1015`), making them costly, nondeterministic LLM tests, not unit tests.
- Turkish fixtures: Kadikoy/Uskudar offices (`:203,334-336,374,381,461`), mocked RAG fee "two thousand five hundred lira" (`:739`) asserted acceptable (`:825`), "Passport fee is two thousand lira" (`:1144`). A fee answer in lira passes.
- Case bug: `test_edge_robot_question` lowercases the message then checks `"Praveen" in msg` (`:795-797`) — that branch can never be true.
- Fixture drift: `PROFILE_SINGLE_APP` is "John", ref `2024-EN-0001` (`:65-73`); `PROFILE_MULTI_APP` Arun has initial `Y***` (`:75-83`) though conftest Arun Sharma is `S***`. Mock dates are 2026-04/05 (`:334-336,460-461`) — past dates relative to Dec 2026, harmless only because APIs are mocked.
- Private-function monkeypatching throughout (`_fetch_all_applications`, `_book_via_api`, `_rag_lookup`, `_ENABLE_TRANSFER`, `_cb_failures`…): tests break on refactors and prove node wording, not integration. Several assertions are substring-or ("review" or "under review", `:211`) so wrong-but-similar text passes.
- Circuit-breaker/SSE fixtures mutate global server state (`:1177-1179,1286-1289`) and the health test leaves the breaker open (`:1338-1343`) with no teardown restore — order dependence for any later health test.
- `test_sse_stream_starts_with_role` (`:1266-1276`) is **not** key-gated and posts a real chat request; offline it depends on fallback behaviour the file never documents. `test_language_defaults_to_english` (`:1230-1236`) locks English as default, contradicting Hindi-first claims in `docs/test_report.md:15-16` and `test_agent_connection.py:45-48`.
- State test (`:1398-1409`) checks the test's own `make_state` helper contains fields it put there — circular; `Intent` import (`:1385`) is unused for validation, intents are a hand-copied list (`:1389-1393`).

### tests/test_edge_cases.py (139 lines, 24 tests)
Purpose: Aadhaar normalization/partial extraction variants + `normalize_date` formats incl. all 12 Hindi month names (`:131-139`).
Risks: largely duplicates `test_aadhaar.py` (same classes/methods) but uses the banned placeholder `123456789012` as the canonical valid number (`:25-52`) — direct contradiction of `test_aadhaar.py:53-56`. `test_hindi_month_lowercase` (`:102-104`) is byte-identical to `test_hindi_month_name` (`:98-100`) — Devanagari has no case; dead test. Turkish fallback `anlayamadim` (`:129`). No invalid-calendar dates (31 Feb), leap years, future DOB, or two-digit years.

### tests/test_handoff.py (122 lines, 10 tests)
Purpose: `POST /handoff` (transferred flag, queue position, audit row) and `POST /guest/info` (hours, fees, auth-required flag, fallback source).
Risks/broken: expects working hours `09:00` (`:81,90`) vs KB 10:00 (finding 4). Fee test accepts Turkish `ucret` (`:98`); fallback test accepts source `Sistem` (`:114`). No status-code assertions anywhere — a 500 with a JSON body containing the right substrings could pass several tests. Handoff always `transferred: true` with a queue position is asserted as correct (`:33-35`) though no operator system exists in scope — the suite certifies a fictional transfer.

### tests/test_intent_detection.py (144 lines, 11 live scenarios)
Purpose: ElevenLabs `simulate_conversation` + LLM-judge criteria for Hindi/English intents (status, booking, documents, fees, complaint, transfer, out-of-scope, legal guardrail, multi-intent).
Risks: live-only (key-gated, `:85-88`), paid, nondeterministic; top-level `elevenlabs` imports (`:17-22`) mean collection fails outright if the SDK is absent, skip or not. Vacuous pass: if `evaluation_criteria_results_list` is empty, the loop asserts nothing (`:138-144`). One scenario is internally inconsistent — `appointment_booking_hi` asks the civil-registry office for a driving-licence renewal (`:34`). `status_check_en` uses a "visa application" (`:64`), a service the product doesn't offer. Criteria are subjective judge prompts; no transcript assertions.

### tests/test_language_detection.py (115 lines, 5 live scenarios)
Purpose: same simulation harness for Hindi/English detection and mid-conversation switching.
Risks: same live/vacuous-pass structure (`:110-115`). English criteria explicitly excuse a Hindi first greeting (`:37`), so "responds in English" is only loosely enforced. No Hinglish (Roman Hindi) scenario — the likeliest real citizen input — and no mixed-script test. Duplicates the harness of `test_intent_detection.py` almost verbatim (maintenance ×2).

### tests/test_logging.py (83 lines, 10 tests)
Purpose: `PIIRedactionFilter` masking of Aadhaar/DOB; logger factory has filter.
Risks: masking keeps first 3 + last 4 digits (`123****9012`, `:31`) — more exposure than `mask_aadhaar`'s `****9012`, and DOB masking keeps the birth year (`:41`). Only `record.msg` strings are tested: no `args` interpolation, exception tracebacks, phone/OTP/email patterns, or Hindi-digit numbers. `test_multiple_pii_in_one_message` accepts two different outputs (`:66`) — loose. `logger.handlers[0]` (`:81`) assumes handler order/count.

### tests/test_schemas.py (34 lines, 3 tests)
Purpose: ElevenLabs system-tool registry: `language_detection` + `end_call` deployable, `transfer_to_number` registered but excluded "until Twilio configured" (`:21-22`).
Risks: asserts exact registry size 3 (`:26`) — brittle; no schema-shape validation of params beyond key presence (`:31-34`). Documents that human transfer by phone is not actually deployable, contradicting handoff/escalate promises elsewhere.

### tests/test_services.py (229 lines, 23 tests)
Purpose: applications lookup/list, appointment booking/list, document requests, services catalogue (5 services, bilingual names, auth flags), citizen deletion.
Risks/broken:
- Unauthenticated access is the tested contract: anyone who knows/guesses `citizen_id` lists applications (`:50-72`), books/cancels (`:86-157`), and `DELETE /citizens/2` succeeds with no auth (`:215-225`). The suite certifies an IDOR/erasure hole as expected behaviour.
- Deletion test destroys Priya for the rest of the session (finding 7).
- `request_ref.startswith("DOC-2026-")` (`:171`) hard-codes the year — breaks in 2027 if the backend uses the current year, or certifies a hard-coded year if it doesn't.
- Header claims "LangGraph node integration… nodes calling real API" (`:2-5`); the file contains no LangGraph imports at all — pure TestClient. Stale docstring.
- No validation tests: invalid service_type/document_type, malformed dates, oversized payloads, or appointment time/office choice (booking API takes only date, `:89-93`).

### tests/voice_e2e_test_roadmap.md (512 lines, 39 manual scenarios)
Purpose: manual live-voice checklist, flows A–N, results table (`:468-512`, all blank).
Risks/broken: prerequisites assume ngrok + ElevenLabs dashboard + `api.seed_data --reset` (`:7-10`) — none verifiable in scope. Test citizens disagree with conftest: Rajesh Sharma/John Fernandes/Ayse Celik/Arjun Joshi (`:13-16`) vs Arun/Priya/…; B1 credentials (last4 `0146`, father `M`, `:71-75`) match no conftest citizen, and C1 says Rajesh's passport is `in_review` (`:116`) while `:13` says additional-documents — internal contradiction. Working hours 8AM–5PM (`:25`, finding 4). Language flow K tests English only (`:360-367`) for a Hindi-first product. Blank results table = no recorded evidence this was ever run; `docs/application_summary.md:41` still counts it as coverage.


## 2. Cross-cutting test gaps

- No tests for: rate limiting, CORS, security headers, prompt injection through chat, KB/manifest integrity (nothing checks manifest ↔ files ↔ fees parity — this analysis did it by hand, §3.1), dashboard, RAG chunking/retrieval quality, or the citizen frontend in `tests/` (frontend tests live in `frontend-app`, §5).
- Assertion style is substring-or throughout; several tests accept Turkish, lira, fictional transfers and unauthenticated deletion as passing. Green here does not mean correct, safe, or India-first.
- Live tests (OpenAI/ElevenLabs) are the only coverage for intent, FAQ grounding, language switching and full-graph flows — exactly the product's core claims — and they are skipped in any keyless CI.

## 3. data/knowledge_base/

### 3.1 Structure and manifest

40 Markdown files = 5 categories × 2 languages (en/hi) × 4 doc types each: appointments (cancel_change, how_to_book, office_info, working_hours), passport / civil_registry / drivers_license (application_process, faq, fees, required_documents), general (appeal_rights, complaint_process, contact, data_protection). Every file has an `Author: Praveen Kumar Jayswal` line at line 3. Sizes are very uneven: appointments ~360–440 words/file, passport ~180–330, civil_registry 83–342, drivers_license 48–130, general 46–75 — the "general" rights/complaint/privacy content a citizen most needs in a dispute is the thinnest.

`manifest.json` (362 lines): 40 entries, each exactly `{id, path, category, category_label, language, doc_type, title}`. Verified by script: no duplicate ids/paths, every manifest path exists, every file is listed. Gaps: **no source URL, no last-verified date, no version/checksum, no jurisdiction (state), no chunk count** — nothing to audit fees against or to detect stale content. `category_label` is English even for Hindi entries. File naming is inconsistent: en files are prefixed in civil_registry/drivers_license/general (`civil_registry_fees.md`, `general_contact.md`) but not in appointments/passport, and hi files are never prefixed — any loader assuming a pattern will miss files; only the manifest is reliable. Numeric tokens match between en/hi pairs (script-checked; sole diff is `18,` vs `18` punctuation), so Hindi fees/times are faithful copies of the English claims — including the wrong ones.

Only 12 of 40 files contain any URL (appointments en/hi, passport en/hi); civil_registry, drivers_license and general cite no source at all, not even parivahan.gov.in as a link (it appears as bare text, `drivers_license/en/driver_license_application_process.md:21`).

### 3.2 Unverified fees and source claims (do not quote to citizens)

All fees are labelled "2026" / "indicative" with no official citation, effective date, or state scope:

| Claim | Where | Problem |
|---|---|---|
| Passport 36p ₹1,500 / 60p ₹2,000 / minor ₹1,000 / minor 60p ₹1,500 / Tatkal +₹2,000 | `passport/en/fees.md:9-16`, repeated `passport/en/faq.md:33`, hi mirrors | No source; "minor 60 pages" and senior/disability "reduced rates" (`fees.md:26-27`) unverified; cash/bank-transfer/instalment payment (`:19-22`) unverified |
| Driving licence ₹150–300 / ₹500–1,000 / test ₹300 / renewal ₹200–500 / duplicate ₹200–400 / IDP ₹1,000 | `drivers_license/en/driver_license_fees.md:7-14` | Ranges with no state or rule citation; "indicative 2026" only |
| Birth/death ₹0–50, late birth ₹500–1,000, marriage ₹100–500, residence ₹50, correction ₹100–200 | `civil_registry/en/civil_registry_fees.md:7-16`, ₹50 repeated `civil_registry_application_process.md:31` | State-varying in reality; presented as one schedule |
| First appeal usually free | `general/en/general_appeal_rights.md:9` | Which scheme/authority unspecified |

Procedure claims that are unverified and several likely wrong for India:
- Passport "collected from the PSK… collection by proxy with notarized power of attorney", mail delivery denied (`passport/en/application_process.md:38-41`, `faq.md:27-28`) — contradicts the normal Speed Post dispatch model; high citizen-harm if believed.
- Passport: walk-ins never accepted, appointment in 3–5 days, standard 5–10 / Tatkal 1–3 business days (`application_process.md:10-11,34-35`); renewal only within 6 months of expiry, both parents must attend for minors, name change needs court order (`faq.md:11,14,20`); 2 biometric photos 51×51mm (`required_documents.md:7`). None sourced.
- Appointments: no-show = 30-day booking ban, third no-show = 90 days + manager notification, max 2 reschedules/month, one-click SMS/email cancel link, real-time slot release (`appointments/en/cancel_change.md:9,42-45,52-55`); "most services require prior appointment", UMANG Aadhaar login, helpline lunch-hour tip (`how_to_book.md:7,14,33`). No source for any of it; the ban policy reads invented/carried-over.
- Working hours/holidays: Sat 10–13 "some offices", lunch closure 13–14 with auto-shifted slots, Eid al-Fitr 3 days / Eid al-Adha 4 days closure, eve-of-holiday 13:00 close, peak/quiet wait-time claims (`working_hours.md:14,23-24,37-38,48-54,68`) — Eid durations especially look like a non-India carryover; conflicts with test/seed hours (finding 4).
- Office info: four generic "Government Service Centre (PSK/ASK)" entries with no address, no phone ("check website"), identical service lists claiming residence/birth/death/family records at PSK/ASK, disabled access "Yes" for all (`office_info.md:11-58`). Useless for actually reaching an office; service claims unverified.
- Civil registry: hospital birth certificate same day + DigiLocker download, home birth within 30 days (FAQ says 21 — `civil_registry_application_process.md:8-16` vs `civil_registry_faq.md:6`), residence certificate by searching DigiLocker "issued documents" or in 10–15 minutes in person (`:22-31`), registrar "officiates" marriage with 2 witnesses and 3–5-day approval, no mention of notice period (`:37-49`).
- Driving licence: learner valid 6 months, permanent after 30 days, fail → reapply after 7 days, age 16 gearless with consent (no engine-capacity limit), medical certificate "40+ / transport" (`driver_license_application_process.md:6-16`, `driver_license_faq.md:6-15`, `driver_license_required_documents.md:9`).
- General: appeal in 30 days, second appeal to "higher authority / Information Commission" (conflates service appeals with RTI), complaint resolution "typically 30 days", DPDP summary with erasure/breach-notification promises (`general_appeal_rights.md:5-9`, `general_complaint_process.md:5-9`, `general_data_protection.md:5-11`). No statute section, authority name, or link.
- Contact placeholders presented as facts: `1800-xxx-xxxx`, `support@sevasarthi.gov.in`, `sevasarthi.gov.in` (`general/en/general_contact.md:7-9`, hi mirror; helpline also `civil_registry_application_process.md:60`, `driver_license_application_process.md:24`). A `.gov.in` identity the demo does not own — citizen-trust and impersonation risk if the RAG answers with it.

### 3.3 Sample of each category × language

- appointments/en `how_to_book.md`: UMANG/india.gov.in links, OTP login, channel table incl. land registry/ESIC/tax (`:47-53`) — services beyond the product's 4, inviting out-of-scope answers.
- appointments/hi `how_to_book.md`: faithful translation, same claims; "स्मार्टफोन पर SMS" (`:17`) mistranslates plain SMS confirmation.
- passport/en `fees.md` / passport/hi `fees.md`: identical numbers; hi adds "(किस्त/एफ़ड़ विकल्प उपलब्ध हो तो)" (`:22`) — garbled instalment wording, still unsourced.
- civil_registry/en `civil_registry_fees.md` / hi `fees.md`: identical table; only file pair with an explicit "indicative, confirm locally" note (`:16`) — the model the other fee files lack.
- drivers_license/en `driver_license_application_process.md` / hi `application_process.md`: terse 24-line process; placeholder helpline in both (`:24`).
- general/en `general_contact.md` / hi `contact.md`: placeholder helpline + invented gov.in email/portal in both languages (`:7-9`).

### 3.4 Per-file purpose (all 40)

Appointments (en+hi pairs): `cancel_change` — cancel/reschedule rules + invented no-show policy; `how_to_book` — portal/phone/app booking channels; `office_info` — 4 generic centres, no addresses; `working_hours` — schedule, holidays, peak times. Passport: `application_process` — 5-step PSK process + collection claim; `faq` — expiry/renewal/minor/lost/name-change; `fees` — table above; `required_documents` — new/renewal/lost document lists. Civil registry: `application_process` — birth/residence/marriage; `faq` — 5 Q&As; `fees` — table above; `required_documents` — birth/marriage/death lists. Drivers licence: `application_process` — learner→permanent→renewal; `faq` — age/download/fail/Aadhaar; `fees` — table above; `required_documents` — 7-item list. General: `appeal_rights`, `complaint_process`, `contact`, `data_protection` — 9–12-line summaries. Hindi files mirror English structure line-for-line (same line counts except passport process 40 vs 41); translation quality is generally clean Devanagari, so risk is content truth, not language.

## 4. docs/ — per file

Tracked (in git): `.gitkeep`, `ARCHITECTURE.md`, `DECISIONS.md`, `application_summary.md`, `auth_flow.md`, `conversation_flow.md`, `langgraph_value.md`, `lessons_learned.md`, `test_report.md`. Untracked local drafts: `API_CONTRACTS.md`, `BUG_REGISTER.md`, `DECISION_LOG.md`, `DESIGN_PROMPTS.md`, `FINAL_JURY_REPORT.md`, `INTEGRATION_MAP.md`, `MILESTONE_TRACKER.md`, `PROJECT_AUTOPSY.md`, `PROJECT_ROADMAP.md`, `RISK_REGISTER.md`, `TEST_RESULTS.md`.

- `docs/.gitkeep` — empty placeholder; dead now that docs exist.
- `docs/API_CONTRACTS.md` (9 lines, untracked) — citizen page, `/health`, chat SSE contract with limits (1–40 msgs, 4000 chars, 20/min/IP), demo-API list with honest "not official government integrations" (`:9`). Risk: contract asserted without tests in scope; `/health` fields and error codes unverified here.
- `docs/ARCHITECTURE.md` (304 lines) — mermaid system/sequence/workflow/node/analytics/ER diagrams. Stale: "FastAPI + SQLite" (`:9,47,83`) vs shared PostgreSQL in untracked docs; Collect Identity "GPT-4o-mini" (`:89,156,161`) vs `DECISIONS.md:25-27` GPT-4o everywhere; nodes call DB "via httpx" (`:61`) — httpx to a database is nonsense; example citizen/last4 (`0018`, Arun, `Mr. Sharma`, `:91-122`) matches no seed; ER schema omits Office, dates, audit citizen hash (`:237-304`). No citizen frontend, rate guard, or browser voice — pre-dates them, unmarked.
- `docs/BUG_REGISTER.md` (16 lines, untracked) — 13 bugs with severity/status; refreshingly honest (voice/RAG unproven, KB audit pending). Stale already: BUG-13 "Playwright… not run" (`:16`) vs the transient failed `test-results/`; "FIXED locally" claims (BUG-08…12) have no evidence links; BUG-05 assigns KB audit to a named person/date unverifiable in repo.
- `docs/DECISIONS.md` (116 lines) — 13 architecture decisions (ElevenLabs auth, stateless, GPT-4o, last-4 auth, SSE sentences, circuit breaker…). Risks: cost/quality claims unbenchmarked (`:34-36`); "equivalent security" for last4+DOB+initial (`:50`) overstates; duplicates/conflicts with untracked `DECISION_LOG.md` (two decision records, no precedence stated).
- `docs/DECISION_LOG.md` (8 lines, untracked) — 26 Dec decisions: same-origin page, browser speech first, 20/min guard, frontend v2 stack, CORS env origins, `VITE_API_BASE_URL`. Clear and current; risk is only that it is untracked and overlaps `DECISIONS.md`.
- `docs/DESIGN_PROMPTS.md` (123 lines, untracked) — Stitch/Figma/v0 prompt pack with good guardrails (no invented fees/data, no Aadhaar fields, reject fake official wording, `:116-123`). Risk: prompts embed exact disclaimer/greeting strings that will drift from `frontend-app/src/i18n.ts`; named fonts Hind/Poppins are not loaded by the app (§5).
- `docs/FINAL_JURY_REPORT.md` (80 lines, untracked) — two-cycle scored review 59→68/100 with evidence rules (`:4-7`). Honest about blockers; scores are judgement, not measurement; cycle-1 table already historical. "FINAL" in the name while `:79-80` says the loop continues.
- `docs/INTEGRATION_MAP.md` (2 lines, untracked) — one-paragraph data-flow map. Accurate at headline level; too thin to integrate from (no endpoints, env vars, or failure modes).
- `docs/MILESTONE_TRACKER.md` (10 lines, untracked) — owners/deadlines to 17 Jan 2027 EY submission. People/dates unverifiable from repo; statuses (TESTING/IN PROGRESS) have no evidence links.
- `docs/PROJECT_AUTOPSY.md` (34 lines, untracked) — reality/evidence table; the most honest status doc (KB unverified, license missing, voice/RAG blocked). Claims "verified earlier" live checks (`:5,13-15`) that cannot be re-verified from the repo; citizen page described as static-only (`:17`), already superseded by frontend-app.
- `docs/PROJECT_ROADMAP.md` (2 lines, untracked) — date list duplicating MILESTONE_TRACKER; one of the two will go stale first.
- `docs/RISK_REGISTER.md` (11 lines, untracked) — 8 risks/mitigations; sound list, no owner/date/residual-risk column.
- `docs/TEST_RESULTS.md` (27 lines, untracked) — layered run log. Internally stale: `:18` Playwright/pytest not run, `:22` vitest 10/10 (matches `sse.test.ts`), build sizes (`:13,21`) no longer match current `dist/` (JS 165,145 B, CSS 9,880 B at analysis). Static/grep "PASS" claims (`:4,16`) are inspection, not execution — labelled as such, to its credit.
- `docs/application_summary.md` (99 lines) — executive/marketing summary. Highest overclaim density: autonomous resolution "24/7, zero wait" (`:12`), "no hallucination" (`:22`), latency "<3s" (`:37`), "219 chunks" (`:40`, unverifiable in scope), "231 automated tests" (`:41` vs 229 functions/243 parametrized, many skipped), "EN/TR switching" (`:52` — Turkish leftover), ElevenLabs certifications/MoU/Gartner $80B/ROI $2.45M–$21M (`:46,57,81-92`) unsourced in-file, rate limit 60/min (`:68`) vs 20/min in API_CONTRACTS, "GDPR Article 17" (`:69`) for an India/DPDP product, GitHub link `github.com/Automaticare` (`:99`). Do not send externally without a truth pass.
- `docs/auth_flow.md` (231 lines) — deterministic workflow auth design, DPDP consent text, retry guidance. Contradictions: Method A is full 12-digit Aadhaar (`:90-100`, collection script asks full number `:114-118`) vs DECISIONS last-4-only and `:185,228` "never ask full"; "no checksum" (`:99`, see test_aadhaar); retention table claims DOB/last-name hashed, 30-day retention (`:149-154`) vs conftest plain-text DOB/father_name and no retention code in scope; masked format `1234****9012` (`:149`) matches neither mask implementation; audit JSON example fields (`:160-171`) don't match test-asserted audit columns.
- `docs/conversation_flow.md` (207 lines) — state diagram, intent/auth/out-of-scope/language design. Stale: tool names (`check_application_status`, `transfer_to_human`, `:79-85`) match no node/test names; language diagram shows only an EN preset, agent named "Praveen", "adding Arabic later" (`:142-178`) — pre-India-first leftovers; blank auth bullet (`:98`); widget-vs-telephony claims (`:180-189`) unverified.
- `docs/langgraph_value.md` (87 lines) — 12 LangGraph-vs-native capabilities with manual test scenarios. Aspirational where Pinecone is absent (BUG-03): RAG chaining/source attribution (`:6,38-41`) cannot currently run; seed names Rajesh/Arjun (`:10,17`) vs conftest Arun/Priya; "no hallucination" (`:39`) unproven.
- `docs/lessons_learned.md` (87 lines) — genuinely useful ElevenLabs/Custom-LLM failure log (workflow transitions, tool-call-only loops, deploy overwriting dashboard). Risks: "Oscar's Auth Principle" quote unattributed (`:45-48`); references `last_system_prompt.txt`, `agent.deploy` behaviour (`:19,43`) unverifiable in scope; open questions (`:50-53`) may be resolved by session-2 findings below them — no closure markers.
- `docs/test_report.md` (44 lines) — honest post-restore report: old pass claims removed, compile-check only (`:5-20`). Best-practice example in this repo. Minor: "see commit notes" for suite result (`:18`) is a dead pointer in-scope; "offline tests cover… language handling" (`:28-30`) is wrong — language tests are live ElevenLabs.


## 5. Frontend

### 5.1 frontend/index.html (122 lines, static fallback)

Purpose: single-file citizen chat (inline CSS/JS), demo disclaimer (`:40`), en/hi select, voice-reply toggle, 5 shortcuts, Web Speech in/out, SSE parsing against same-origin `/v1/chat/completions` (`:88`). Text is inserted via `textContent` (`:75,95`) — XSS-safe by construction. No external requests except the chat POST.

Risks/broken/dead:
- Language change calls `greet()` which wipes chat + history (`:76,103`) — the exact bug `docs/BUG_REGISTER.md:14` says was fixed in frontend-app; the fallback still has it. Toolbar/shortcut/notice/button labels never translate (only placeholder + status strings, `:73-74,103`); `lang` attribute updates but visible UI stays English.
- `aria-live="polite"` on the whole chat (`:58`) + per-delta `bubble.textContent` updates (`:95`) re-announce the streaming answer repeatedly to screen readers.
- No timeout, abort/stop, retry, or offline state: a hung fetch leaves `busy=true` forever (`:84-98`); on error the user bubble stays but history is popped (`:97`), and an empty stream stores the error text as the assistant's history turn (`:96`).
- Enter sends without IME-composition check (`:101`); shortcuts aren't disabled while busy (guarded only inside `send`, `:81`); `scrollIntoView({behavior:'smooth'})` ignores `prefers-reduced-motion` despite the CSS block (`:34,75`).
- Speech: raw answer spoken whole incl. markdown/URLs (`:78`); recognition `start()` has no try/catch (`:117`), interim results overwrite anything typed (`:114`), `speechSynthesis?.cancel()` assumes the API exists in clear/stop handlers (`:104,107`).
- Emoji as icons (🔊/🎤, `:47,62`), no skip link, favicon, manifest, OG tags or `<noscript>`; buttons/select height from padding alone (`:18,32`) likely under the 48px design rule; conversation id from `Math.random` (`:72`); inline script/style means no CSP can be strict. Duplicates i18n strings, shortcuts and SSE logic from frontend-app — drift already visible.

### 5.2 frontend-app/src/ — per file

`src/main.tsx` (13 lines) — StrictMode root render, throws if `#root` missing. Clean.
`src/vite-env.d.ts` (9 lines) — types `VITE_API_BASE_URL` only; `VITE_DEV_BACKEND_URL` untyped (used via `loadEnv` in config, so harmless).
`src/sse.ts` (25 lines) — pure `parseSseLine`/`splitSseBuffer`; malformed/tool-call/non-string deltas → `''`. Solid; note it silently swallows server error payloads, so an error JSON stream looks like an empty answer upstream.
`src/sse.test.ts` (63 lines, 10 vitest cases) — SSE parsing, i18n key parity, 5 shortcuts, speech langs, demo-warning, `cleanForSpeech`. Name undersells scope (also tests i18n/speech). No tests for `api.ts` streaming/abort/timeout, `App.tsx` behaviour, or `speech.ts` voice selection — the risky code is untested at unit level.
`src/api.ts` (99 lines) — `streamChat`: POST history slice(-20), `elevenlabs_extra_body{language,conversation_id}`, 60s timeout combined via `AbortSignal.any`, 429→`RateLimitError`, delta streaming. Risks: where `AbortSignal.any` is unavailable the timeout is silently dropped (`:46-48`); timeout covers the whole stream, so a slow-but-alive answer dies at 60s; final `TextDecoder` flush missing, so a multi-byte Devanagari character split at EOF can be lost (`:86,97`); no content-type check; `API_BASE` strips only one trailing slash, no whitespace trim (`:25`); answer is `trim()`ed, losing intentional formatting edges (`:98`).
`src/speech.ts` (85 lines) — recognition ctor lookup, `cleanForSpeech` (strip URLs/markdown, sentence split incl. `।`), voice pick + async-voices wait, stop. Risks: sentence regex splits decimals/abbreviations; underscores stripped from reference numbers (`:41`); first voice matching language prefix may be wrong region; `voiceschanged` listener leaks when the 600ms timeout wins (`:68-76`, guarded by `done` but never removed); `speak()` returns true even if no voice ever speaks (`:80`); no utterance error/end handling.
`src/i18n.ts` (137 lines) — typed `UiStrings`, full en/hi parity (test-enforced), 5 shortcuts each, `SPEECH_LANG` en-IN/hi-IN. Risks: tagline stays Roman Hindi in both (`:44,90`); Hindi status strings use masculine verb forms for SevaSarthi (`सोच रहा है`, `सुन रहा हूँ`, `:110,118`) — decide the persona's grammar once; "Application status" shortcut (`:82,128`) invites an auth flow the demo page elsewhere warns citizens not to feed real identifiers into; "Documents" prompt names no service (`:84,130`), guaranteeing a clarifying round-trip.
`src/styles.css` (37 lines) — Tailwind directives, ivory/navy base, gold focus ring, reduced-motion. Risks: font stack names Hind/Noto Sans Devanagari/Poppins but nothing loads them (no `@font-face`/link anywhere) — rendering falls back to system fonts, so design-doc typography claims are unproven; gold focus outline on gold selected buttons is low-contrast.
`src/App.tsx` (442 lines) — the citizen chat: language toggle keeping conversation (`:95-102`), shortcuts with Lucide icons (`:20,330-346`), streaming bubbles, stop/retry/offline/timeout states, mic with editable transcript, voice reply, skip link, safe-area composer. Generally the best-engineered file in scope. Risks:
  - Defaults to English (`:37,40`) despite Hindi-first product claims; greeting bubble stays in the old language after switching (history excludes it, so backend context and visible chat diverge).
  - `aria-live="off"` on conversation (`:349`) + status-only announcements (`:425-427`): screen-reader users hear "Answer ready" but not the answer. Streaming re-announce was fixed by silencing, not by announcing the final text.
  - Reset/new-chat during a stream: abort fires, but the aborted `send` finally-block still runs `setBusy(false)` + focus and its catch sets status "Stopped" over the fresh chat (`:85-93,163-190`); language change mid-stream completes with old-language strings/speech (`t`/`lang` captured, `:104-192`).
  - Bubbles state grows unbounded (render slices last 100, `:353`); history capped 40 (`:135,160`) but API sends 20 (`api.ts:55`) — silent context loss on long chats; module-level `nextId` (`:28`) shared across remounts.
  - Mic transcript overwrites typed input (`:214-220`); stopping the mic manually still announces "Heard you" via `onend` (`:228-233`) even if nothing was heard; `toggleVoiceReply` calls `stopSpeaking()` inside a state updater (`:242-247`) — side effect in updater, double-invoked under StrictMode dev.
  - Scroll-to-end on every streamed delta (`:71-74`) fights a user reading earlier messages; shortcut icon array is index-coupled to i18n order (`:20,331-332`) — reordering strings silently mismatches icons; skip link targets `<main>`, not the composer (`:251,259`).

### 5.3 frontend-app configs and other files

- `index.html` (22 lines) — meta/OG/Twitter, favicon, manifest, noscript. No `og:image`/`og:url`; absolute `/favicon.svg`, `/manifest.webmanifest`, `/assets/…` paths break under a sub-path deployment (no Vite `base` set).
- `package.json` (32 lines) — React 18.3, lucide-react; dev: Vite 5, TS 5, Tailwind 3, vitest, Playwright + axe. No `engines`, no lint/format script, **no e2e script** (Playwright must be invoked manually — how it gets forgotten). Caret ranges; lockfile resolves newer (vite 5.4.21, typescript 5.9.3).
- `package-lock.json` (3,172 lines, lockfile v3) — consistent with package.json name/version 0.2.0. Present but the whole `frontend-app/` is untracked, so reproducibility depends on committing it.
- `vite.config.ts` (23 lines) — dev proxy `/v1` + `/health` to `VITE_DEV_BACKEND_URL` (default 127.0.0.1:8000), preview 4173. Risks: `loadEnv(mode, cwd, '')` reads **all** env vars into the config process (`:10`) — safe only while nothing secret is referenced; preview has no proxy, so `npm run preview` chat fails unless the backend serves `dist/` same-origin (e2e mocks hide this); no `base`, no build sourcemap/chunk policy.
- `tsconfig.json` (1 line, minified JSON) — strict, noUnusedLocals/Parameters, bundler resolution. `include` covers only `src` + `vite.config.ts`: **`e2e/citizen.spec.ts` and `playwright.config.ts` are never type-checked**. `allowImportingTsExtensions` is set but unused; single-line formatting makes diffs unreadable.
- `tailwind.config.js` (26 lines) — ivory/paper/navy/gold palette, font stack (unloaded, above), 48px touch tokens. Content globs cover index + src. Clean.
- `postcss.config.js` (6 lines) — tailwind + autoprefixer. Clean.
- `playwright.config.ts` (27 lines) — mobile Pixel 7 + desktop Chrome, trace on failure, webServer builds+previews, `PLAYWRIGHT_CHROMIUM_PATH` escape hatch. Risks: `reuseExistingServer: true` (`:24`) can silently test a stale server; retries 0; no CI reporter/artefact config.
- `e2e/citizen.spec.ts` (128 lines, 12 tests × 2 projects) — mocked-SSE tests: load/overflow, round trip, XSS-as-text, empty, Hindi toggle keeps chat, shortcut, 429/500 retry UI, Enter-to-send, axe critical/serious, touch ≥44px, long-word overflow; asserts frontend never sends system-role messages (`:13-14`). Gaps: everything is mocked (no live backend, voice, mic, TTS, stop, new-chat, timeout, offline); axe runs only on initial English screen; touch threshold 44px vs the 48px design rule (`:109-118`); "focus visible" in the keyboard test name is never asserted (`:92-99`); assertion inside route handler (`:14`) may not fail the test cleanly. The transient `test-results/` showed 4 failures in the last local run — which tests is no longer recoverable since the folder was deleted mid-analysis; `docs/TEST_RESULTS.md`/`BUG_REGISTER.md` still claim Playwright not run.
- `.env.example` (6 lines) — correctly warns `VITE_*` ships to browser; dev backend default matches vite config. Clean.
- `.gitignore` (4 lines) — node_modules, dist, .env.local, tsbuildinfo. Missing `test-results/`, `playwright-report/`, `.env*` variants — traces with screenshots can be committed by accident.
- `README.md` (38 lines) — run/build/config + honest limits; says static page "remains the same-origin fallback served at /citizen" (`:5-6`) — serving claim depends on backend code outside scope; backend port 8000 here vs 8080 in older docs/roadmap.
- `public/favicon.svg` (1 line) — navy/gold mark, no text. Clean. `public/manifest.webmanifest` (1 line) — standalone PWA manifest, `lang: en` only, relative `start_url`/icon; but there is **no service worker**, so install/offline expectations the manifest creates are unmet.
- `dist/` (ignored build output: index 1,274 B, CSS 9,880 B, JS 165,145 B) and `tsconfig.tsbuildinfo`, `node_modules/` — present locally, correctly gitignored, but their presence plus untracked source means "what was tested" ≠ "what is in git". Bundle is a single JS chunk; no code-splitting (acceptable at this size, ~53 kB gzip per TEST_RESULTS).

## 6. Broken / dead / drift inventory (quick list)

- Dead: `tests/eval/` placeholder; `docs/.gitkeep`; `generate_valid_aadhaar`/`hashlib` imports in conftest; `allowImportingTsExtensions`; manifest-without-service-worker; `transfer_to_number` registered-but-undeployable (`test_schemas.py:21-22`) while handoff tests assert transfers succeed.
- Broken-by-contradiction: auth placeholder/status (finding 1); working hours (finding 4); `test_core_system.py:797` impossible assertion; `test_edge_cases.py:102-104` duplicate test; `test_services.py:171` hard-coded year; static frontend language-wipe (`frontend/index.html:103`).
- Drift pairs that will diverge: `frontend/index.html` vs `frontend-app/`; `docs/DECISIONS.md` vs `docs/DECISION_LOG.md`; `docs/MILESTONE_TRACKER.md` vs `docs/PROJECT_ROADMAP.md`; `docs/test_report.md` vs `docs/TEST_RESULTS.md`; en/hi KB (currently in numeric parity — keep it that way with a script, since no test guards it); i18n strings vs DESIGN_PROMPTS embedded strings.
- Untracked-everything risk: the entire citizen frontend and 11 docs exist only in this working tree. Until committed, every "implemented/fixed" claim in them is one `git clean` from gone, and reviewers cannot see the code the jury report scores.

## 7. What I did not verify

Backend/agent/rag/dashboard code (outside scope; only import targets and contradictions with in-scope files were checked), live Render/ElevenLabs/Pinecone state, official fee schedules against government sources (fees are flagged unverified, not corrected), and actual test execution. Numbers above (229 test functions, 40 KB files, manifest parity, bundle sizes) were counted by script from the files as read.
