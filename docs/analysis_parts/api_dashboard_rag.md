# Line-by-Line Code Analysis — `api/`, `dashboard/`, `rag/`

> Scope: every source file in `api/`, `dashboard/`, and `rag/` under
> `~/workspace/sevasarthi_fix`, read line by line. `__pycache__/*.pyc`
> files are compiled artefacts, not source, and are excluded.
> This is a read-only analysis: no existing file was edited.
> Line references are `file.py:LINE` (or `LINE–LINE`) against the
> versions read on 26 Dec 2026.
>
> Severity tags used below: **[BUG]** wrong behaviour today,
> **[RISK]** security/privacy/data-loss exposure, **[DEAD]** unused or
> unreachable code, **[SMELL]** maintainability/consistency issue.

## Inventory (15 source files, 3,302 lines)

| File | Lines | One-line purpose |
|---|---|---|
| `api/__init__.py` | 0 | Empty package marker |
| `api/server.py` | 37 | Standalone FastAPI app wiring auth+handoff+services |
| `api/models.py` | 184 | SQLAlchemy models, engine, session factory |
| `api/auth.py` | 361 | Identity verification (Aadhaar+DOB, app-ref, voice webhook) |
| `api/services.py` | 461 | Applications, appointments, documents, erasure, catalog |
| `api/handoff.py` | 217 | Human handoff + unauthenticated guest FAQ |
| `api/twilio_webhook.py` | 106 | ElevenLabs/Twilio caller personalisation |
| `api/seed_data.py` | 327 | Fictional Indian seed data + seeding CLI |
| `dashboard/__init__.py` | 2 | Comment-only package marker |
| `dashboard/app.py` | 779 | Streamlit analytics dashboard (9 pages) |
| `dashboard/insights.py` | 146 | GPT-4o insight generation over metrics + docs RAG |
| `rag/__init__.py` | 2 | Comment-only package marker |
| `rag/chunker.py` | 143 | Markdown → overlapping chunks |
| `rag/embed.py` | 189 | Chunk → OpenAI embeddings → Pinecone (citizen KB) |
| `rag/embed_elevenlabs.py` | 179 | Same pipeline for ElevenLabs docs (separate index) |
| `rag/retriever.py` | 159 | Pinecone query + LLM/TTS context formatting |

Dependency shape (within scope): `api/server.py` → `auth`, `handoff`,
`services`, `models`. Every `api/*` module → `api/models.py` and
`agent/logging_config.get_logger` (outside scope). `api/auth.py` →
`agent.tools.aadhaar`, `agent.tools.app_ref`, and lazily
`agent.tools.date_parser` + `api.seed_data`. `rag/embed.py` →
`rag/chunker.py`. `dashboard/app.py` → raw SQL against the tables in
`api/models.py` (no ORM import) and lazily `dashboard/insights.py`.
`dashboard/insights.py` and `rag/embed_elevenlabs.py` share the
ElevenLabs Pinecone index by env-var convention only.

---

# Part 1 — `api/`

## 1.1 `api/__init__.py` (0 lines)

- **Purpose:** makes `api` a package so `api.server`, `api.models`
  etc. import as absolute modules.
- **Key logic:** none; the file is empty.
- **Dependencies / side effects:** none.
- **Risks:** none. Note the whole codebase assumes the repo root is
  on `sys.path` (absolute imports like `from api.models import …`);
  running any module from inside `api/` will fail.

## 1.2 `api/server.py` (37 lines)

- **Purpose:** standalone FastAPI entry point for the mock government
  backend (`uvicorn api.server:app --port 8001`, L4–6).
- **Key logic:**
  - L8–14: imports `asynccontextmanager`, `FastAPI`, the three
    routers, and `init_db`.
  - L17–20: `lifespan` runs `init_db()` once at startup, then yields.
    No shutdown work.
  - L23–28: app metadata — title, version `0.1.0`, description
    honestly says "Mock government backend".
  - L30–32: mounts `auth_router` (`/auth/*`), `handoff_router`
    (`/handoff`, `/guest/info`), `services_router` (root-level paths).
  - L35–37: `GET /health` returns `{"status": "ok"}`.
- **Dependencies:** `fastapi`, `api.auth/handoff/services/models`.
  Importing this module transitively imports `agent.logging_config`
  and `agent.tools.*` (via `api/auth.py`), so the "standalone" API
  cannot run without the `agent/` package present.
- **Side effects:** at import time, `api/models.py` creates the DB
  engine; at startup, `init_db()` creates tables. No seeding — a
  fresh standalone boot serves an empty database (auth always fails,
  no offices → no appointment slots).
- **Risks / bugs / dead code:**
  - **[BUG] Twilio router not mounted.** `api/twilio_webhook.py`
    exists but is never included here (only `agent/server.py`
    includes it — verified by grep). Run standalone, `POST
    /twilio/inbound` is a 404. Either mount it or document that
    this entry point is partial.
  - **[RISK] No middleware at all:** no CORS, no authentication, no
    rate limiting, no request-size limits. Every router mounted
    here is publicly callable as-is (see §1.4/§1.5).
  - **[SMELL]** `/health` is shallow — it returns ok even if the
    database is unreachable, so Render/uptime checks cannot detect
    a dead DB. (Contrast the deployed backend health shape recorded
    in project memory, which comes from `agent/server.py`.)
  - **[SMELL]** No `if __name__ == "__main__"` runner; uvicorn CLI
    only. Fine, but the docstring is the only run instruction.

## 1.3 `api/models.py` (184 lines)

- **Purpose:** single source of truth for persistence — SQLAlchemy
  ORM models for citizens, applications, auth audit, appointments,
  document requests, conversation analytics, offices; engine +
  session factory; `init_db()` / `get_db()`.
- **Key logic:**
  - L28: `load_dotenv()` at import.
  - L30–43: `normalize_database_url()` rewrites `postgres://` and
    plain `postgresql://` to `postgresql+psycopg2://` because the
    project ships psycopg2-binary, not psycopg v3. URLs already
    naming a driver, and SQLite URLs, pass through unchanged.
    Correct and well explained in its docstring.
  - L46–52: `DATABASE_URL` from env, default
    `sqlite:///data/citizens.db`; engine with `echo=False`,
    `pool_pre_ping=True`; `SessionLocal`; declarative `Base`.
  - L56–70 `Citizen`: `aadhaar_hash` unique+indexed (raw Aadhaar
    never stored), names, `father_name` default `""`,
    `date_of_birth` as **String** `DD/MM/YYYY`, `gender` default
    `"M"`, nullable indexed `phone_number` (E.164 comment),
    `language_preference` default `"en"`, `created_at`.
  - L73–87 `Application`: FK to citizens (indexed), unique indexed
    `application_ref`, free-text `service_type`/`status` (allowed
    values only in comments), `notes`, string dates, `office`.
  - L91–103 `AuthAuditLog`: timestamp, indexed `session_id`,
    `method`, `attempt_number`, `result`, nullable
    `citizen_id_hash`, `failure_reason`. Docstring: "No raw PII".
  - L106–118 `Appointment`: FK citizen, service, string
    date/time, office **name string** (not FK), status default
    `confirmed`.
  - L121–132 `DocumentRequest`: FK citizen, type, unique
    `request_ref` (`DOC-YYYY-NNNN` comment), status, estimated days.
  - L135–155 `ConversationLog`: analytics row per Custom-LLM
    request — intent, workflow node, auth status, plain integer
    `citizen_id` (**no FK**), language, timings, `rag_query`,
    `rag_score`, node/tool-chain/API-call columns (L152–155) that
    the dashboard's Node Details page depends on.
  - L159–170 `Office`: unique name, city default `"New Delhi"`,
    comma-separated `services` string, open/close `HH:MM`,
    `slot_duration_min` default 60.
  - L173–175 `init_db()`: `Base.metadata.create_all(engine)`.
  - L178–184 `get_db()`: generator yielding a session, closing in
    `finally`. Used as a FastAPI dependency everywhere.
- **Dependencies:** `sqlalchemy`, `python-dotenv`, env
  `DATABASE_URL`; psycopg2-binary in production.
- **Side effects:** **importing this module loads `.env` and creates
  an engine** (L28, L50). Any import — tests, seed script, auth
  webhook's lazy seed import — binds to whatever `DATABASE_URL`
  is set at first import; changing env later has no effect.
- **Risks / bugs / dead code:**
  - **[RISK] No migrations.** `create_all` only creates missing
    tables; it never adds new columns to existing tables. The
    L152–155 analytics columns therefore do not appear in a
    pre-existing production DB — which is exactly why
    `dashboard/app.py` defensively checks `"intent_classify_ms" in
    df.columns` etc. Schema drift is handled by reader-side guards,
    not by the schema owner.
  - **[SMELL] Stringly-typed domain:** dates (`DD/MM/YYYY` vs
    `YYYY-MM-DD` in different tables), times, statuses, service
    types, gender, language are all unconstrained `String`. No
    `CheckConstraint`, no `Enum`, no length limits (`String`
    without length is fine on Postgres/SQLite but documents
    nothing). Invalid values can only be caught in endpoint code —
    and mostly are not (see services).
  - **[SMELL] No relationships / no `ondelete`.** Referential
    cleanup is manual in `services.delete_citizen_data`;
    `ConversationLog.citizen_id` has no FK at all, so orphan
    analytics rows are possible if deletion is ever done elsewhere.
  - **[SMELL] Timezone-naive storage of aware defaults:**
    `default=lambda: datetime.now(timezone.utc)` (L70 etc.) writes
    tz-aware values into naive `DateTime` columns; Postgres
    `timestamp without time zone` silently drops the offset. The
    dashboard then compares against naive `datetime.utcnow()`
    (§2.2) — consistent only by accident, and IST display is
    impossible without knowing the convention.
  - **[SMELL] `get_db` has no rollback.** If an endpoint raises
    after `db.add()` but before `commit()`, the session is closed
    with a pending transaction; SQLAlchemy rolls back on close, so
    this is safe but implicit. Endpoints that commit mid-flow
    (auth audit) cannot be made atomic with later writes.
  - **[SMELL] SQLite default path is relative** (`data/citizens.db`
    relative to CWD) and the `data/` directory is not created here;
    starting uvicorn from the wrong directory either fails or
    silently uses a different empty DB. `pool_pre_ping=True` is
    meaningless for SQLite (harmless).
  - **[SMELL] `normalize_database_url` is duplicated verbatim** in
    `dashboard/app.py:66–79`. Two copies to keep in sync; the
    dashboard copy exists because the dashboard avoids importing
    `api.models` (which would also give it `load_dotenv`, see §2.2).

## 1.4 `api/auth.py` (361 lines)

- **Purpose:** caller identity verification for the voice agent.
  Three endpoints under `/auth`: Aadhaar+DOB (primary), app-ref +
  last name (secondary), and an ElevenLabs webhook variant using
  Aadhaar last-4 + DOB + father's initial (STT-friendly). Audit
  logging on the first two; progressive en/hi failure guidance.
- **Key logic:**
  - L14–24: imports; `validate_aadhaar`/`mask_aadhaar` from
    `agent.tools.aadhaar`, `validate_app_ref` from
    `agent.tools.app_ref`, models + `get_db`.
  - L28: router prefix `/auth`, tag `authentication`.
  - L33–74: Pydantic models. `AuthRequestAadhaar` /
    `AuthRequestAppRef` carry `session_id`, client-supplied
    `attempt_number=1`, `language="en"`. `AuthWebhookRequest`
    (L56–66) has only the three KBA fields — no session, no
    attempt, no language. `AuthResponse`: `is_error`, `message`,
    optional `citizen_profile` dict, optional `guidance`.
  - L80–82 `hash_aadhaar`: unsalted SHA-256 hex of the digit string.
  - L86–113 `_citizen_to_safe_profile`: looks up the citizen's most
    recent application (highest `id`) for ElevenLabs dynamic
    variables; returns `citizen_id`, `first_name`,
    `last_name_initial` (`"S***"`), `gender`, `language_preference`,
    plus `application_ref`/`application_status` when present.
  - L116–136 `_log_audit`: inserts `AuthAuditLog` and **commits
    immediately**.
  - L139–157 `_failure_guidance`: attempt 1 → retry; 2 → one more
    attempt + app-ref alternative; ≥3 → transfer to operator.
    English if `language == "en"`, Hindi (romanised) otherwise.
  - L163–218 `POST /auth/verify/aadhaar`: logs attempt; coerces
    language to `en`/`hi`; format-validates Aadhaar (12 digits, no
    checksum — comment L173); strips spaces/hyphens, hashes, looks
    up citizen; compares DOB by exact string equality after
    `strip()`; audits every outcome; success message
    `Welcome/Namaste, {first_name}.`
  - L222–293 `POST /auth/verify/webhook`: strips non-digits from
    last-4 and requires exactly 4; normalises DOB via lazily
    imported `agent.tools.date_parser.normalize_date`; father
    initial = first char upper, must be alpha; queries citizens by
    DOB, filters by father initial in Python; then — because only
    hashes are stored — **re-derives every seed citizen's full
    Aadhaar** via lazily imported `api.seed_data.generate_valid_aadhaar`
    + `SEED_CITIZENS` (L270–281) to find whose hash matches a
    candidate and whose last 4 match. All failures raise the same
    generic `401` (good anti-enumeration). Success always greets
    with Hindi "Namaste" (L291).
  - L296–361 `POST /auth/verify/app-ref`: format-validates ref,
    upper-cases it, finds application → citizen, compares last
    name case-insensitively; audits; same success shape.
- **Dependencies:** FastAPI, Pydantic, SQLAlchemy session,
  `agent.logging_config`, `agent.tools.aadhaar/app_ref/date_parser`,
  `api.models`, and (webhook only) `api.seed_data` — an unusual
  runtime dependency of a production endpoint on seed fixtures.
- **Side effects:** one committed `auth_audit_log` row per
  aadhaar/app-ref attempt (success or failure); info logs per
  attempt. Webhook writes **no** audit row.
- **Risks / bugs / dead code:**
  - **[RISK] No rate limiting or server-side lockout anywhere.**
    `attempt_number` is client-supplied (L42, L52) and only selects
    guidance text; a caller can send `attempt_number: 1` forever.
    The "3 attempts then transfer" policy exists only in prose.
    Combined with distinct failure messages — "Aadhaar number not
    found" (L194) vs "Date of birth did not match" (L205), "Application
    reference not found" (L326) vs "Last name did not match"
    (L348) — the two non-webhook endpoints are enumeration oracles
    for valid Aadhaar numbers / application refs. The webhook's
    single generic 401 shows the safer pattern was known.
  - **[RISK] Unsalted SHA-256 of a structured 12-digit number**
    (L80–82, duplicated in `seed_data.py:21–23`). Aadhaar space is
    small and structured; anyone with the DB (or the audit log's
    `citizen_id_hash`, which **is** the Aadhaar hash, L202/L211)
    can brute-force/reverse hashes offline. A keyed HMAC with a
    server secret would be the standard fix; at minimum the audit
    log should not store the same value used as the lookup key.
  - **[RISK] Webhook logs raw PII** (L236): last-4, full DOB, and
    father initial are written to the info log, contradicting the
    module docstring "No raw PII in logs or responses" (L6). The
    other endpoints log only session/attempt/language.
  - **[BUG] Webhook only works for seed citizens.** Matching is
    done by regenerating Aadhaars from `SEED_CITIZENS` (L274–281);
    any real citizen inserted by another path can never pass
    webhook auth, silently (generic 401). The comment at L269
    acknowledges the missing `last4_digits` column. It is also
    O(candidates × 23) hash computations per call — trivial at
    seed scale, wrong shape for production.
  - **[BUG] DOB format brittleness differs per endpoint.** Aadhaar
    path does exact string match against stored `DD/MM/YYYY`
    (L199–200) with no normalisation, so `15-03-1990` or
    `1990-03-15` from a client fails as "did not match" even when
    correct; webhook path normalises via `normalize_date`
    (L244–248). Same credential, different strictness.
  - **[SMELL] `citizen_id_hash` is overloaded:** in app-ref flow it
    stores `hash_aadhaar(application_ref)` (L344, L354) — a hash of
    a non-secret, guessable reference, misnamed in the audit trail.
  - **[SMELL] Inconsistent failure contract:** aadhaar/app-ref
    return HTTP 200 with `is_error: true`; webhook raises HTTP
    401. Callers (ElevenLabs dispatch vs agent tools) must handle
    both conventions.
  - **[SMELL] `citizen_id` in the profile (L102) is the sequential
    DB id**, and every `services.py` endpoint trusts a bare
    `citizen_id` with no token — auth here issues no credential,
    so "authenticated" state is purely conversational. See §1.5.
  - **[BUG, latent] `citizen.last_name[0]` (L104)** raises
    `IndexError` if `last_name` is ever empty string (column is
    `nullable=False` but `""` is allowed). Same pattern in
    `services.py:221,249`.
  - **[DEAD] `mask_aadhaar` imported (L22) but never used** in this
    file.
  - **[SMELL]** Webhook success greeting is Hindi-only (L291) even
    for `language_preference="en"` citizens; the other endpoints
    localise (L216, L359). Webhook also skips `_log_audit`, so
    dashboard auth metrics undercount the voice path entirely.

## 1.5 `api/services.py` (461 lines)

- **Purpose:** the citizen-services surface — application status,
  appointment slots/booking/cancel, document requests, DPDP-style
  erasure, and the bilingual service catalog with INR fees.
- **Key logic:**
  - L13–21: imports (`uuid`, FastAPI, models). Router has **no
    prefix** (L25) — paths are root-level (`/applications`, …).
  - L30–124: Pydantic models + `SERVICES_CATALOG` (L83–119): five
    services (passport ₹1500, id_card ₹100, driver_license ₹500,
    civil_registry ₹200, general_inquiry free/`requires_auth=False`)
    with Hindi+English names/descriptions; `SlotResponse` L121–124.
  - L128–167 `_generate_slots_for_office`: returns `[]` if the
    service is not in the office's comma-separated list; parses
    open/close `HH:MM`; walks the next 7 **business** days starting
    **tomorrow**, emitting slots every `slot_duration_min` minutes,
    skipping `(office, date, time)` triples in the booked set.
  - L170–187 `GET /appointments/slots/{service_type}`: loads all
    offices + all confirmed appointments, generates, sorts by
    `(date, time)`, returns **first 3** (voice-friendly).
  - L190–196 `ESTIMATED_COMPLETION`: static status→text map.
  - L201–227 `GET /applications/{ref_number}`: upper-cases ref,
    404 if absent, returns status + citizen first name, last-name
    initial, `citizen_id`, notes, dates, office.
  - L230–257 `GET /applications?citizen_id=`: 404 if citizen
    absent; all their applications, newest first. (Note: omits
    `citizen_id` in each item, unlike the single-lookup response.)
  - L261–338 `POST /appointments`: citizen must exist; past-date
    check via `date.fromisoformat`; duplicate check (same citizen+
    service+date+confirmed → 409); regenerates all slots, filters
    to `preferred_date` if given, books the earliest remaining
    slot, commits, refreshes.
  - L341–353 `GET /appointments/{citizen_id}`: list, no citizen
    existence check (unknown id → `[]`, unlike applications list).
  - L356–372 `DELETE /appointments/{appointment_id}`: 404 if
    absent, 409 if not `confirmed`, else sets `cancelled`, commits.
  - L375–388 `GET /documents/{citizen_id}`; L391–421
    `POST /documents/request`: citizen check, per-type estimated
    days map, ref `DOC-2026-{4 hex chars}`, status `processing`.
  - L424–454 `DELETE /citizens/{citizen_id}`: bulk-deletes document
    requests, appointments, applications, conversation logs, then
    the citizen; one commit; returns per-table counts. Auth audit
    logs deliberately retained (docstring L426–431).
  - L458–461 `GET /services`: returns the static catalog.
- **Dependencies:** FastAPI/Pydantic/SQLAlchemy, `api.models`,
  `agent.logging_config`. No auth dependency on any route.
- **Side effects:** DB writes on book/cancel/document/erasure;
  info logs including citizen ids and refs.
- **Risks / bugs / dead code:**
  - **[RISK — biggest in scope] No authentication or authorisation
    on any endpoint.** Anyone who can reach the API can: read any
    application by guessing/enumerating refs (L201, and the
    response leaks `citizen_id` + name + notes), list any citizen's
    applications/appointments/documents by sequential id
    (L230/L341/L375), book or **cancel anyone's appointment**
    (L261/L356), create document requests for anyone (L391), and
    **permanently erase any citizen** (L424) — the DPDP erasure
    endpoint itself is unauthenticated, so it is a data-destruction
    vector, not just a privacy feature. `requires_auth` in the
    catalog (L88–117) is descriptive metadata; nothing enforces it.
    This is survivable only while the API is reachable solely by
    the agent backend — that assumption is nowhere enforced or
    documented in code.
  - **[BUG] Double-booking race.** Slot availability is
    check-then-insert (L296–327) with no unique constraint on
    `(office, appointment_date, appointment_time)` and no locking;
    two concurrent requests can book the same slot. Same shape for
    the duplicate-appointment check (L282–293).
  - **[BUG] Booking window traps:** slots start tomorrow and cover
    7 business days (L146–151), so `preferred_date` = today passes
    the past-date check (L273: only `< today` rejected) but then
    matches no slot → misleading 409 "try a different date"
    (L309–310). Weekends and dates >7 business days out behave the
    same. An **invalid** date string is swallowed (L278–279
    `except ValueError: pass`) and also ends in that 409 instead
    of a 400. `preferred_date` is a required `str` (L47), so the
    `if request.preferred_date:` guards only matter for `""`.
  - **[BUG, latent] Slot generator can loop forever / overrun:**
    `slot_duration_min <= 0` makes the inner `while` (L153–163)
    never advance past close. A slot may also start before close
    and end after it (e.g. 16:30 + 60 min in a 17:00 office).
    `office.services.split(",")` (L138) does not strip spaces, so
    `"passport, id_card"` would never match `id_card`. Malformed
    `open_time` raises `ValueError` → 500.
  - **[BUG] Document ref collisions:** `DOC-2026-` + 4 hex chars
    (L401) is a 65,536-value space with a unique constraint and no
    retry — collisions surface as unhandled `IntegrityError` 500s,
    increasingly likely as requests accumulate (birthday bound:
    ~50% by ~300 requests). Year is hardcoded `2026`. Seed refs
    `DOC-2026-0001…0003` live in the same space.
  - **[SMELL] Unbounded queries:** all confirmed appointments are
    loaded to compute booked slots (L179, L296) — fine at demo
    scale, O(all bookings ever) per call in production; past
    confirmed appointments are never excluded.
  - **[SMELL] Inconsistent not-found semantics:** applications list
    404s on unknown citizen (L234–235); appointments/documents
    lists return `[]` (L344, L378). Single-application lookup
    tolerates a missing citizen row with `"Unknown"`/`"?***"`
    (L220–221) — masking FK corruption instead of surfacing it.
  - **[SMELL] Unvalidated free text:** `service_type` and
    `document_type` accept any string; unknown service simply
    yields no slots (409), unknown document type silently gets
    5 days (L408). Catalog ids are not used for validation.
  - **[DEAD] `datetime`/`timezone` imported (L14), never used.**
  - **[SMELL]** Fees are duplicated: catalog `fee_inr` here vs
    `FEE_SCHEDULE_INR` in `seed_data.py:39–44` (which is itself
    unused, §1.8) vs fee amounts embedded in seed application
    notes. Three places to drift.
  - **[SMELL]** Erasure retains `auth_audit_log` rows whose
    `citizen_id_hash` is the Aadhaar hash (§1.4) — linkable to the
    erased citizen by anyone who knows the Aadhaar, which weakens
    the "only hashed identifiers" justification (L430).

## 1.6 `api/handoff.py` (217 lines)

- **Purpose:** human-operator handoff logging and unauthenticated
  guest-mode FAQ (Hindi + English keyword matching).
- **Key logic:**
  - L29–54: request/response models. `HandoffRequest`
    (session, reason, auth_attempts, language), `HandoffResponse`
    (`transferred`, `message`, `queue_position`), guest models.
  - L59–64 `HANDOFF_REASONS`: four known reason codes → English text.
  - L68–137 `GUEST_FAQ`: six entries per language (hours, address,
    documents, fees, appointment, application status), each with
    keyword list, answer, source; appointment/status entries carry
    `requires_auth: True`. Answers point to UMANG/DigiLocker.
  - L141–154 `_find_faq_answer`: lower-cases the question, picks
    the FAQ list for the exact language (fallback English), returns
    the **first** entry with any keyword as substring.
  - L160–194 `POST /handoff`: resolves reason text, logs, writes an
    `AuthAuditLog` row with `method="handoff"`,
    `result="transferred"`, `failure_reason=<reason>`, commits;
    returns `transferred=True`, hardcoded `queue_position=3`,
    localised message (English vs Devanagari Hindi).
  - L198–217 `POST /guest/info`: keyword lookup; on no match,
    localised fallback offering verification/operator.
- **Dependencies:** FastAPI/Pydantic/SQLAlchemy, `api.models`
  (`AuthAuditLog`, `get_db`), logger. No RAG, no auth — by design.
- **Side effects:** one audit row per handoff; info logs (guest
  queries log language only, not the question — good).
- **Risks / bugs / dead code:**
  - **[SMELL] Docstring vs route mismatch:** module docstring says
    `GET /guest/info` (L5); the route is `POST` (L198).
  - **[SMELL] Mock transfer presented as real:** `transferred` is
    always `True` and queue position always 3 (L182, L191); no
    operator system is contacted. Acceptable for a mock, but any
    caller/UI trusting `transferred` is misled — the response does
    not mark itself simulated.
  - **[SMELL] Audit-table overloading:** handoffs are written into
    `auth_audit_log` with `failure_reason` holding the handoff
    reason (L170–177). Downstream, `dashboard/app.py` auth success
    rate excludes `transferred` rows (denominator success+failure)
    while `dashboard/insights.py` auth failure rate includes them
    in the denominator (§2.3) — the same table yields two different
    "auth failure rates".
  - **[BUG, minor] Language handling is inconsistent:** any
    `language != "en"` gets the Hindi handoff message (L184–188)
    and Hindi guest fallback (L214–217), but `_find_faq_answer`
    falls back to the **English** FAQ list for unknown languages
    (L144) — so `language="fr"` can return an English answer with
    a Hindi fallback. Hindi handoff message embeds the English
    `reason_text` untranslated (L187). Roman-Hindi guest questions
    mostly miss: the `hi` keyword lists are Devanagari except
    `"khula"`/`"open"` (L71), and `"open"` in the Hindi list means
    an English question with `language="hi"` matches hours.
  - **[SMELL] Substring keyword matching** (L147): first-match
    order dependence (a question mentioning both fees and documents
    gets whichever entry is earlier), and short English keywords
    false-positive (`"need"` L115, `"where"` L110, `"open"` L105
    inside other words/contexts). No stemming, no scoring.
  - **[SMELL]** `reason` is unvalidated free text stored verbatim
    (L166, L176) — arbitrary strings land in the audit table and
    are echoed into the user-facing message via `reason_text`
    fallback (L166, L185), a minor injection-into-TTS surface.

## 1.7 `api/twilio_webhook.py` (106 lines)

- **Purpose:** ElevenLabs personalisation webhook: on inbound
  Twilio call, look the caller up by phone number and return
  `conversation_initiation_client_data` — dynamic variables +
  first-message/language override. Known number → partial auth
  (Aadhaar last-4 only); unknown → full KBA (docstring L8–10).
- **Key logic:**
  - L31–36 `TwilioInboundRequest`: `caller_id`, `agent_id`,
    `called_number`, `call_sid` (all required strings).
  - L40–106 `POST /twilio/inbound`: exact-match lookup
    `Citizen.phone_number == caller_id` (L55); if found, builds a
    Hindi/English greeting asking for Aadhaar last-4 (L69–79) and
    returns `caller_name`, `caller_known="true"`, `citizen_id`
    (stringified), `language_preference`, plus agent override
    `first_message` + `language` (L81–95). If not found, returns
    only `caller_known="false"` (L101–106) — no greeting override.
- **Dependencies:** FastAPI/Pydantic/SQLAlchemy, `api.models`,
  logger. Mounted only by `agent/server.py`, not `api/server.py`
  (§1.2).
- **Side effects:** info logs containing the full caller phone
  number (L52, L99) and recognised citizen's first name (L66).
  No DB writes, no audit row.
- **Risks / bugs / dead code:**
  - **[RISK] No webhook authentication.** Nothing verifies the
    request actually came from ElevenLabs/Twilio (no signature,
    no shared secret). Anyone who can reach the endpoint can POST
    any `caller_id` and learn whether that number is registered,
    plus the citizen's first name, sequential `citizen_id`, and
    language (L83–88) — a phone-number enumeration + PII oracle
    that also feeds the unauthenticated `services.py` endpoints.
  - **[DEAD] `latest_app` is queried (L59–64) and never used** —
    the application context the comment promises ("for context")
    is not returned. Dead DB query on every recognised call.
  - **[BUG, minor] Language override uses the raw stored value:**
    `lang` is normalised for the greeting (L69), but
    `dynamic_variables.language_preference` (L87) and override
    `language` (L92) pass `citizen.language_preference` verbatim;
    an unexpected stored value (column is free text) would send
    ElevenLabs an invalid language while greeting in English.
  - **[SMELL] Exact phone match only:** no E.164 normalisation, so
    `09876500001` / `+91 98765 00001` / missing `+91` all miss and
    fall to full KBA. Seed phones are `+91…` (only 5 of 23 citizens
    have one), so the known-caller path is narrow by construction.
  - **[SMELL]** `agent_id`/`called_number` are required by the
    model but never read — if ElevenLabs ever omits one, the
    webhook 422s and personalisation silently fails.

## 1.8 `api/seed_data.py` (327 lines)

- **Purpose:** fictional Indian demo data + seeding CLI
  (`python -m api.seed_data [--reset]`). 23 citizens, 26
  applications, 6 offices, 5 appointments, 3 document requests.
- **Key logic:**
  - L21–23 `hash_aadhaar`: same unsalted SHA-256 as `auth.py`.
  - L26–35 `generate_valid_aadhaar(first_10)`: deterministic last
    two digits from weighted sums — explicitly **not** a real
    checksum (Aadhaar has no public one); always 12 digits given
    10 digit chars. This determinism is load-bearing: `auth.py`'s
    webhook re-derives Aadhaars from here (§1.4).
  - L39–44 `FEE_SCHEDULE_INR`; L49–73 `SEED_CITIZENS` tuples
    `(first_10, first, last, father, dob DD/MM/YYYY, lang, phone|None,
    gender)` — sequential `3100000001…23`, 16 `hi` / 7 `en`, only
    5 with phones; L77–179 `SEED_APPLICATIONS` (refs `2024-IN-NNNN`,
    mixed statuses, INR fees in notes, 2024–25 dates);
    L182–195 `SEED_OFFICES` as **module-level ORM instances**
    (Delhi/Mumbai/Bengaluru/Chennai/Hyderabad/Kolkata, 09:00–17:00
    except Bengaluru 08:00–16:00, 60-min slots);
    L198–204 appointments with day offsets relative to today
    (incl. one `-30` completed); L207–211 document requests.
  - L215–320 `seed(reset)`: if reset, bulk-deletes document
    requests → appointments → applications → citizens → offices
    (FK-safe order), commits, prints that analytics tables are
    preserved; `init_db()`; if citizens already exist and not
    reset, prints and returns; else inserts citizens, `flush()` for
    ids, applications, offices (`add_all(SEED_OFFICES)`), dynamic
    appointments, document requests, single `commit()`; prints a
    3-citizen sample (names + app refs, no Aadhaar).
  - L323–327 argparse CLI with `--reset`.
- **Dependencies:** `api.models` (incl. `Base`, `engine` — see dead
  code), `argparse`, `hashlib`. Importing it creates the engine via
  `api.models` side effects.
- **Side effects:** DB writes/deletes as above; stdout prints.
  `--reset` is destructive to the five seed tables.
- **Risks / bugs / dead code:**
  - **[BUG] Module-level ORM instances reused across sessions:**
    `SEED_OFFICES` objects (L182–195) are added via
    `db.add_all(SEED_OFFICES)` (L283). Calling `seed()` twice in
    one process (e.g. tests, or reset-then-seed in a REPL) re-adds
    instances already persistent/detached from the first session —
    SQLAlchemy can raise `InvalidRequestError`/identity conflicts,
    and after a reset-delete the same objects carry stale PKs.
    Constructing fresh `Office(...)` rows inside `seed()` avoids
    the whole class.
  - **[SMELL] Docstring/help drift:** `seed()` docstring says reset
    clears four tables and lists them without offices (L218–220),
    but code also deletes offices (L228) and the print says so
    (L231). CLI help says "Drop and recreate tables" (L325) — it
    deletes rows; schema is never dropped, so stale columns
    survive a "reset".
  - **[BUG, minor] Partial-seed trap:** the early return (L239–242)
    triggers on `Citizen.count() > 0` alone. If a previous run
    died after citizens committed (or offices were manually
    cleared), re-running without `--reset` refuses to repair the
    missing applications/offices, and slot booking then 409s
    forever. No `try/except`/rollback around the insert block —
    a mid-seed failure leaves the session to be closed by
    `finally` (L319–320) with uncommitted work rolled back, which
    is safe but unreported beyond the traceback.
  - **[SMELL] Seed data internal inconsistencies:** several
    applications sit at offices whose `services` list does not
    include that service — e.g. passport applications at
    "Passport Seva Kendra, Mumbai" whose services are
    `id_card,civil_registry` (L185–186 vs L93–95, L140–142,
    L152–154, L168–170), id_card at "Transport Office, Bengaluru"
    (`driver_license,passport`, L187–188 vs L136–138, L172–174).
    Harmless for status lookup; confusing if office/service
    consistency is ever asserted. Office naming is also odd:
    a *Passport* Seva Kendra not offering `passport`, an *Aadhaar*
    Seva Kendra offering it.
  - **[SMELL] Predictable credentials:** Aadhaar first-10s are
    sequential from `3100000001`, DOBs/father names are in this
    file, and the webhook auth (§1.4) accepts exactly these —
    anyone with repo access can authenticate as any seed citizen.
    Fine for fictional demo data; dangerous if seed data ever
    reaches a real deployment unchanged (the deployed backend was
    seeded, per project memory — so these 23 identities are live
    demo accounts and should be treated as public).
  - **[DEAD] `FEE_SCHEDULE_INR` (L39–44) is never read** anywhere
    (grep-verified); `Base` and `engine` imports (L18) are unused.
  - **[SMELL]** `generate_valid_aadhaar` assumes exactly 10 digit
    characters; non-digits raise `ValueError`, wrong length
    silently produces a non-12-digit result. Name overpromises
    ("valid") though the docstring is honest.

---

# Part 2 — `dashboard/`

## 2.1 `dashboard/__init__.py` (2 lines)

- **Purpose:** package marker; comments claim implementation in
  "ISSUE-19 through ISSUE-22" tracking call analytics, auth
  metrics, intent distribution, cost per call.
- **Risks:** **[SMELL] stale comment** — the dashboard is fully
  implemented in `app.py`, and there is no cost-per-call anywhere
  in it. The comment describes an old plan, not the code.

## 2.2 `dashboard/app.py` (779 lines)

- **Purpose:** Streamlit analytics dashboard over
  `conversation_logs` + `auth_audit_log`: Overview, Intents &
  Performance, Auth & Language, Knowledge Gaps, Conversation
  Flows (Sankey), Node Details, System Health, AI Insights, Logs.
  SevaSarthi ivory/navy/gold branding, "Boliye, Seva Sunegi".
- **Key logic:**
  - L18–26: imports; `sys.path.insert` of repo root so
    `dashboard.insights` imports when run as a script.
  - L28–64: page config + inline CSS/header via
    `st.markdown(unsafe_allow_html=True)` (static strings only).
  - L66–85: duplicated `normalize_database_url` (see §1.3) and a
    module-level engine from `DATABASE_URL` env, default SQLite.
  - L90–103: `load_conversation_logs` / `load_auth_audit_logs` —
    `@st.cache_data(ttl=30)`, `SELECT * … ORDER BY timestamp DESC`,
    **bare `except` → empty DataFrame**.
  - L106–130 `get_filtered_data`: stops the page with an info
    message if no conversation data; parses timestamps; applies
    sidebar date range (24h/7d/30d/all) to **conversation df only**;
    returns `(df, auth_df)`.
  - L136–198 `page_overview`: KPIs (requests, conversations, avg
    response, resolution/escalation rates where resolved =
    not-`escalate`), hourly volume line, turns-per-conversation
    (max `message_count`), pre-escalation intent breakdown.
  - L204–277 `page_intents`: intent distribution + summary table,
    response-time min/P50/P95/max + per-minute trend, node timing
    (classify avg/P95; service = total − classify) with column
    guards for newer schema.
  - L283–339 `page_auth`: authenticated vs unauthenticated
    requests, auth success rate + failure-reason/method charts
    from audit log, language distribution + per-language auth
    rate/response table.
  - L345–379 `page_knowledge`: RAG query count, avg score,
    low-score (<0.4) count/table (the knowledge gaps), score
    "distribution" chart.
  - L385–502 `page_flows`: per-conversation intent sequences;
    Sankey START → intents → END (self-transitions dropped,
    colour-coded nodes, Plotly imported inline L460); top-10 paths;
    entry/exit points; depth metrics.
  - L508–571 `page_health`: threshold anomalies — escalation
    >20%/>10%, avg latency >3000/>2000 ms, auth failure >30%/>15%,
    resolution <70%/<85%, hourly volume spike/drop — plus
    threshold metric row.
  - L577–600 `page_insights`: button → lazily imports
    `dashboard.insights.generate_insights(df, auth_df)`, renders
    priority-iconed recommendations.
  - L606–611 `page_logs`: latest 100 rows, 8 columns.
  - L617–740 `page_node_details`: per-node executions/avg/P95,
    tool-chain analysis + trigger rates, API-call volume; guards
    for `service_node_name`/`tool_chain_triggered`/`api_calls_count`
    columns.
  - L748–779 navigation: `pages` dict (9 entries), sidebar radio,
    date-range selectbox (`key="date_range"`, default All Time),
    auto-refresh checkbox, `pages[selection]()` dispatch.
- **Dependencies:** `streamlit`, `pandas`, `sqlalchemy`,
  `plotly` (flows page only), `dashboard.insights` (lazy),
  `DATABASE_URL` env. Reads tables owned by `api/models.py` via
  raw SQL — column names are an implicit contract.
- **Side effects:** creates an engine at import; every rerun may
  query the DB (30 s cache); AI Insights button triggers paid
  OpenAI/Pinecone calls via `insights.py`. No DB writes.
- **Risks / bugs / dead code:**
  - **[BUG] Auto-refresh is an infinite rerun loop** (L774–776):
    checking the box calls `st.rerun()` immediately with no sleep,
    so the app reruns continuously as fast as it can render,
    hammering the DB (mitigated only by the 30 s data cache) and
    pinning a CPU. A timed refresh (e.g. `streamlit-autorefresh`
    or sleep-then-rerun) is required; as written the feature is
    unusable.
  - **[BUG] Volume spike/drop checks the oldest hour, not the
    last** (L547–556): `groupby("hour")` sorts ascending, so
    `hourly_counts.iloc[0]` is the earliest hour in range; the
    anomaly labelled "Last hour" compares that against the mean.
  - **[BUG] NaN-to-int crashes:** `intent_table` (L222),
    `lang_table` (L336–337), `node_table` (L656–657),
    `tc_table` (L705) do `.round(0).astype(int)` on mean columns;
    if every `response_time_ms` for a group is NULL, the mean is
    NaN and `astype(int)` raises `ValueError`, crashing the page.
    Guards check the column overall, not per-group.
  - **[SMELL] Errors are indistinguishable from emptiness:**
    loaders swallow all exceptions (L94–95, L102–103), so DB down /
    wrong `DATABASE_URL` / missing table all render as "No
    conversation data yet" (L112). Note this module never calls
    `load_dotenv()` (unlike `api/models.py` and
    `dashboard/insights.py`), so a local `.env`-only
    `DATABASE_URL` is missed when Streamlit is launched directly —
    it silently falls back to the SQLite default and shows the
    empty state. On Render the env var is real, so production is
    unaffected.
  - **[SMELL] Auth data is never date-filtered** (L106–130 filters
    only `df`): Auth page, Health auth-failure rate, and Insights
    all mix all-time auth rows with date-filtered conversation
    rows. Selecting "Last 24 Hours" does not mean what the sidebar
    implies for those numbers.
  - **[SMELL] Metric definitions flatter the system:** resolution
    rate = share of requests whose intent is not `escalate`
    (L143–146, L513–516) — every non-escalated request counts as
    resolved, including failures and guest FAQs; health thresholds
    then judge that number. Turns-per-conversation uses max
    `message_count` (L169), trusting the writer's semantics.
  - **[SMELL] Time handling:** `datetime.utcnow()` (L118,
    deprecated in Python 3.12+) compared against DB timestamps
    that are tz-naive-by-accident (§1.3); no IST conversion
    anywhere, so hourly charts are UTC for an Indian service.
  - **[SMELL] Unbounded `SELECT *`** (L93, L101) loads both tables
    fully into memory every cache miss; Logs page then shows
    `head(100)` (L610) of an already-complete load, and assumes
    the 8 named columns exist (KeyError on old schema — unlike
    Node Details, no guard).
  - **[SMELL] Score "distribution"** (L367) bar-charts the raw
    `rag_score` series (one bar per query, index order), not a
    histogram — unreadable beyond a handful of queries.
  - **[RISK] No dashboard authentication:** anyone with the URL
    sees conversation logs, RAG query text (citizen questions),
    auth failure reasons, and can trigger paid GPT-4o insight
    generation. Acceptable only if the deployment URL is treated
    as a secret / access-controlled elsewhere — nothing in code
    enforces it.
  - **[SMELL]** Docstring (L4–12) lists 8 pages and omits Node
    Details (the 9th, L754); `use_container_width=True` is
    deprecated in newer Streamlit in favour of `width=`.

## 2.3 `dashboard/insights.py` (146 lines)

- **Purpose:** LLM insight engine — summarises conversation/auth
  metrics, retrieves ElevenLabs-docs context from Pinecone, asks
  GPT-4o for 3–5 JSON recommendations (rag/performance/pattern).
- **Key logic:**
  - L13–24: imports, `load_dotenv()`, index name from
    `PINECONE_ELEVENLABS_INDEX` (default `elevenlabs-docs`),
    embedding model constant.
  - L27–53 `_get_platform_context(query, top_k=3)`: returns `""`
    if no `PINECONE_API_KEY`; else embeds the query, queries the
    ElevenLabs index, formats `[source]: text[:500]` blocks;
    **all exceptions swallowed** (`except Exception: pass`).
  - L56–106 `generate_insights(df, auth_df=None)`: empty df → `[]`;
    computes total, escalation rate, avg response, RAG low-score
    (<0.4) subset, intent counts, classify avg, auth failure rate;
    builds a text metrics summary including up to 5 knowledge-gap
    query strings; fetches platform context for a fixed query.
  - L109–146: GPT-4o chat completion (temperature 0.3), system
    prompt demanding specific/actionable/platform-aware JSON array;
    strips markdown fences if present; `json.loads`; on any
    exception returns a single `{"type": "error", …}` insight
    containing `str(e)`.
- **Dependencies:** `pandas`, `openai`, `pinecone`, `dotenv`;
  env `PINECONE_API_KEY`, `PINECONE_ELEVENLABS_INDEX`,
  `OPENAI_API_KEY` (implicit via `OpenAI()`). Fresh clients are
  constructed per call (L34–35, L110).
- **Side effects:** paid OpenAI embedding + GPT-4o calls and a
  Pinecone query per invocation; sends metric summaries and raw
  low-score `rag_query` texts to OpenAI.
- **Risks / bugs / dead code:**
  - **[BUG] Crash when classify timing is absent:** `classify_avg`
    is `None` when the column is missing/all-null (L79), but the
    summary f-string formats it as `{classify_avg:.0f}` (L94) —
    `TypeError` raised **before** the `try` block (L109), so it
    propagates and crashes the AI Insights page instead of
    returning the error insight. This is precisely the
    old-schema case the dashboard elsewhere guards against.
  - **[BUG] Unguarded column assumptions:** `df["intent"]`,
    `df["response_time_ms"]`, `df["rag_query"]`, `df["rag_score"]`
    (L66–76) raise `KeyError` on schema drift, also outside the
    `try`. `auth_df["result"]` (L85) likewise.
  - **[SMELL] Auth failure rate denominator** includes handoff
    `transferred` rows (L84–86: failures / all rows), disagreeing
    with `dashboard/app.py` (§1.6). With many handoffs the rate is
    diluted toward zero.
  - **[RISK] Citizen query text leaves the system:** knowledge-gap
    `rag_query` strings (L100–101) are embedded in the GPT-4o
    prompt. Queries can contain names/refs spoken by citizens;
    there is no redaction. Same for the metrics summary generally.
  - **[SMELL] Fragile output contract:** fence-stripping (L140–141)
    assumes a newline after the opening fence; `json.loads`
    result is returned unchecked — if the model returns a JSON
    object instead of an array, `app.py` iterates its keys and
    `insight.get(...)` raises `AttributeError`. No schema
    validation of `type/priority/title/detail`.
  - **[SMELL] Error leakage + silent degradation:** exception text
    is shown to the dashboard user (L145–146), while Pinecone
    failures are silently swallowed (L50–51) so insights quietly
    lose platform context with no signal. No timeout or
    `max_tokens` on the GPT-4o call; model name `gpt-4o`
    hardcoded (cost/latency choice not configurable).
  - **[DEAD] `datetime` imported (L14), never used.**
    `auth_df: pd.DataFrame = None` (L56) is a wrong annotation
    (should be `| None`), cosmetic.

---

# Part 3 — `rag/`

## 3.1 `rag/__init__.py` (2 lines)

- **Purpose:** package marker; comments map chunker/embedder/
  retriever files.
- **Risks:** **[SMELL] incomplete map** — `embed_elevenlabs.py`
  (the second embedder) is not mentioned. Otherwise accurate.

## 3.2 `rag/chunker.py` (143 lines)

- **Purpose:** split knowledge-base markdown into embedding-ready
  chunks: by `##` headers first (semantic boundaries), then by
  size with overlap. Driven by `data/knowledge_base/manifest.json`.
- **Key logic:**
  - L20–26: `KB_DIR` = `<repo>/data/knowledge_base`,
    `MANIFEST_PATH`, constants `MAX_CHUNK_SIZE=800` chars,
    `CHUNK_OVERLAP=100`, `MIN_CHUNK_SIZE=50`.
  - L29–34 `Chunk` dataclass: `id`, `text`, `metadata`.
  - L37–40 `load_manifest`: `json.load` of the manifest (verified:
    40 docs, 20 en / 20 hi, categories appointments/civil_registry/
    drivers_license/general/passport ×8).
  - L43–58 `_split_by_headers`: new section at each `## ` line
    (header kept with its content); preamble before the first
    header (incl. `#` title) becomes its own section; empties
    dropped.
  - L61–82 `_split_by_size`: if ≤800 chars return as-is; else walk
    with 100-char overlap, preferring to break at the last `.` or
    newline inside the window.
  - L85–130 `chunk_document(doc_meta)`: resolves `KB_DIR /
    doc_meta["path"]`, warns + returns `[]` if missing, reads
    UTF-8, splits, drops sections/sub-chunks <50 chars, emits
    `Chunk(id="{doc_id}_chunk_{section}_{sub}", metadata={doc_id,
    category, language, doc_type, title, chunk_index=section})`.
  - L133–143 `chunk_all_documents`: manifest → all chunks, logs
    counts.
- **Dependencies:** stdlib + `agent.logging_config`; the manifest
  and markdown files under `data/knowledge_base/` (outside scope,
  verified present).
- **Side effects:** file reads + logging only. Deterministic ids
  make re-embedding idempotent at the Pinecone upsert level.
- **Risks / bugs / dead code:**
  - **[BUG, latent] `_split_by_size` can loop forever:** after a
    sentence-boundary break, `start = end - overlap` (L80). If the
    only `.`/`\n` in the window sits just after `start` (e.g.
    break at `start+2`), the next `start` moves **backwards** and
    the same break is found again — infinite loop. Real KB text
    (dense sentences) makes this unlikely, but a document with a
    long unpunctuated stretch after an early period triggers it.
    A `start = max(start + 1, end - overlap)` guard fixes it.
  - **[SMELL] Short content is silently lost:** sections and
    sub-chunks under 50 chars are dropped (L107–115) — a short but
    complete answer (e.g. a fee line under its own header) never
    reaches the index, with no log.
  - **[SMELL] `chunk_index` is the section index** (L126), repeated
    across sub-chunks of one section and skipping dropped
    sections — it does not order chunks within a document.
    Metadata carries no source path, so a retrieved chunk cannot
    be traced to its file beyond `doc_id`.
  - **[SMELL] Header model is shallow:** only `## ` splits; `###`
    subsections stay glued to their parent, and a `#` title +
    intro becomes a chunk of its own if ≥50 chars (often
    low-value retrieval bait). Devanagari sentence punctuation
    (`।`) is not a break candidate in `_split_by_size`, so Hindi
    sections break at newlines/periods or mid-sentence at 800.
  - **[SMELL] Manifest trust:** `doc_meta["path"/"id"/"category"/
    "language"/"doc_type"]` are indexed without validation
    (KeyError aborts the whole run, L92/L116–124), and `path` is
    joined without sanitisation (`../` would escape `KB_DIR`).
    Acceptable for a repo-owned manifest; brittle as a pipeline.

## 3.3 `rag/embed.py` (189 lines)

- **Purpose:** offline indexing CLI for the citizen KB:
  chunk → OpenAI `text-embedding-3-small` (1536-d) → Pinecone
  serverless index (cosine, aws/us-east-1). Flags `--reset`,
  `--validate`, `--validate-only`.
- **Key logic:**
  - L17–34: `load_dotenv()` at import; model/dimension constants;
    `INDEX_NAME` from `PINECONE_INDEX_NAME` (default
    `gov-citizen-services`); batch size 50.
  - L37–47 client factories: Pinecone key checked with a clear
    `ValueError`; OpenAI client unchecked (`OpenAI()` raises its
    own error if `OPENAI_API_KEY` is missing).
  - L50–73 `ensure_index`: list indexes; on reset delete + sleep
    5 s; create if absent; poll `describe_index(...).status.ready`
    every 2 s until ready.
  - L76–98 `embed_chunks`: batches of 50 texts per embeddings
    call; zips chunks with `response.data`; metadata = chunk
    metadata + full `text` (so retrieval needs no second store).
  - L101–112 `upsert_vectors`: batched upsert, logs total count.
  - L115–150 `validate`: five fixed queries (3 Hindi, 2 English)
    with expected categories; prints PASS/WARN/FAIL by top-1
    category. Expected `drivers_license` (L122) matches the
    manifest category — note this differs from the services
    catalog id `driver_license` (§1.5), a naming split across the
    codebase.
  - L153–189 `run()` pipeline + argparse.
- **Dependencies:** `openai`, `pinecone`, `dotenv`,
  `rag.chunker`, `agent.logging_config`; env `PINECONE_API_KEY`,
  `PINECONE_INDEX_NAME`, `OPENAI_API_KEY`; network + paid API.
- **Side effects:** creates/deletes a Pinecone index (`--reset`
  is destructive, no confirmation prompt), upserts vectors,
  spends OpenAI embedding tokens. Import loads `.env` and freezes
  `INDEX_NAME` from the environment at import time.
- **Risks / bugs / dead code:**
  - **[SMELL] No retry/backoff** despite the docstring's "Handles
    batching for API rate limits" (L5): a 429 from OpenAI or
    Pinecone aborts the run mid-pipeline, possibly after
    `--reset` already deleted the index — leaving retrieval with
    an empty/partial index until a successful re-run. Re-running
    is idempotent (deterministic ids), which is the saving grace.
  - **[SMELL] Stale vectors are never removed:** upsert overwrites
    same-id chunks, but if a document shrinks or is removed from
    the manifest, its old chunk ids remain in the index and keep
    being retrieved. Only `--reset` (full delete) cleans up.
  - **[BUG, latent] `zip(batch, response.data)` (L89)** silently
    truncates if the API returns fewer embeddings than inputs,
    and ignores `embedding_data.index` ordering. In practice the
    API returns one per input in order; the code would not notice
    if it didn't.
  - **[SMELL] Unbounded readiness poll** (L69–71): if index
    creation stalls, the CLI hangs forever logging every 2 s; the
    fixed `sleep(5)` after delete (L57) can race a slow deletion
    and fail the recreate with "already exists".
  - **[SMELL] Validation output mangles Hindi:** results are
    ascii-encoded with `errors="replace"` (L148), so the Hindi
    test queries print as `?`s — the PASS/WARN signal survives,
    the query text does not. `--validate-only` does not ensure
    the index exists first (L158–161), so it fails with a raw
    Pinecone error on a fresh account.
  - **[SMELL]** Chunk text duplicated into Pinecone metadata
    (L93) is the retrieval design (§3.5 depends on it); metadata
    size limits are not a concern at 800 chars, but every
    re-embed rewrites full text.

## 3.4 `rag/embed_elevenlabs.py` (179 lines)

- **Purpose:** parallel indexing CLI for ElevenLabs platform docs
  into a separate Pinecone index (`PINECONE_ELEVENLABS_INDEX`,
  default `elevenlabs-docs`), consumed by `dashboard/insights.py`
  for platform-aware recommendations.
- **Key logic:**
  - L21–38: `load_dotenv()` at import; `DOCS_DIR =
    <repo>/elevenlabs_documentations`; same model/dims/batch and
    chunk constants as `chunker.py`, redeclared locally.
  - L41–45: its own `Chunk` dataclass (duplicate of
    `rag/chunker.py:29–34`).
  - L48–89 `_chunk_markdown`: regex split on `\n(?=##\s)`;
    sections <50 dropped; ≤800 kept whole; larger sections split
    by paragraphs with 100-char tail overlap; ids
    `el-{doc}-{section}[-{sub}]`; metadata only
    `{source, category: "elevenlabs_docs"}`.
  - L92–104 `chunk_all_docs`: globs `*.md` in `DOCS_DIR`, chunks
    each, logs totals.
  - L107–171 `run(reset, validate_after)`: inline copy of
    `embed.py`'s ensure-index/embed/upsert logic; optional
    validation with five English platform queries, top-2.
  - L174–179 argparse (`--reset`, `--validate`; no
    `--validate-only`).
- **Dependencies:** `openai`, `pinecone`, `dotenv`,
  `agent.logging_config`; env `PINECONE_API_KEY`,
  `PINECONE_ELEVENLABS_INDEX`, `OPENAI_API_KEY`; a docs directory
  that must exist on disk.
- **Side effects:** same class as `embed.py` — index create/delete,
  upserts, paid embeddings.
- **Risks / bugs / dead code:**
  - **[BUG] Source directory does not exist in this repo:**
    `elevenlabs_documentations/` is absent (verified), and nothing
    else references it. `chunk_all_docs` therefore globs zero
    files, `run()` embeds/upserts **zero vectors without error**,
    and `--validate` prints FAIL for every query. Worse, the
    failure is silent in normal mode: the dashboard insights
    engine then queries an empty/nonexistent index and degrades
    to context-free recommendations (§2.3). The pipeline looks
    runnable but has no input.
  - **[SMELL] Duplicated pipeline:** chunking constants, `Chunk`,
    ensure-index, embed, and upsert logic are copy-pasted from
    `chunker.py`/`embed.py` with small divergences (paragraph
    splitting vs sentence splitting; metadata without
    language/doc_type/title). Fixes (e.g. retry, stale-vector
    cleanup) must be made twice; the two chunkers already behave
    differently on the same markdown.
  - **[BUG, minor] Oversized single paragraphs pass through:** if
    one paragraph exceeds 800 chars, it becomes `current` whole
    (L80) and is emitted oversized (L82–87) — chunk size is a
    soft target here, unlike `chunker.py`'s hard-ish cap. The
    100-char overlap slice (L77) can also cut mid-word.
  - **[SMELL]** `chunk_all_docs` globs twice (L96, L103) just to
    count files; metadata lacks `language`, so this index can
    never serve `retriever.search`'s language filter — correct
    only because insights queries it unfiltered.
  - Same unbounded readiness poll / delete-race / no-retry issues
    as `embed.py` (L118–134, L141–153).

## 3.5 `rag/retriever.py` (159 lines)

- **Purpose:** query-time RAG — embed the question, search
  Pinecone with language (+optional category) filter, return
  scored chunks; format them for LLM prompts or for TTS.
  Used by agent nodes `faq_answer` and `status_check`
  (grep-verified, outside scope).
- **Key logic:**
  - L11–22: `load_dotenv()` at import; model + `INDEX_NAME` from
    `PINECONE_INDEX_NAME` (must match `embed.py`'s env/default —
    convention, not shared constant).
  - L25–32 `RetrievalResult`: text, category, doc_type, title,
    score.
  - L35–39 `_get_clients`: **new Pinecone + OpenAI clients on
    every call**; Pinecone key passed as
    `os.getenv("PINECONE_API_KEY")` with no presence check.
  - L42–99 `search(query, language="en", category=None, top_k=3)`:
    embeds query, builds filter `{language[, category]}`, queries
    with metadata, maps matches to `RetrievalResult` (text from
    metadata, defaulting `""`), logs query prefix + result count
    + top score.
  - L102–117 `format_context`: `[Source i: title (category)]`
    blocks for LLM grounding; `""` when empty.
  - L120–159 `format_context_tts`: strips markdown headers,
    bullets, numbered lists, measurements (`5x6 cm`), long
    parentheticals (>30 chars), collapses whitespace, joins
    results, truncates to first 3 sentences.
- **Dependencies:** `openai`, `pinecone`, `dotenv`,
  `agent.logging_config`; env `PINECONE_API_KEY`,
  `PINECONE_INDEX_NAME`, `OPENAI_API_KEY`; an index populated by
  `rag/embed.py` with `text` in metadata.
- **Side effects:** one paid embedding call + one Pinecone query
  per search; logs the first 50 chars of every query (L93–96) —
  citizen question text in logs.
- **Risks / bugs / dead code:**
  - **[RISK] No failure handling:** missing keys, OpenAI/Pinecone
    outages, or a missing index raise straight into the calling
    LangGraph node. There is no degraded "answer without RAG"
    path in this module; whether callers catch is outside scope,
    but the retriever itself offers no safety net — notable
    because voice latency/availability depends on it.
  - **[SMELL] No relevance threshold:** top-k results are returned
    however low their cosine score; an off-topic question still
    injects 3 chunks into the LLM context (`format_context`),
    inviting grounded-sounding irrelevance. The dashboard treats
    <0.4 as a knowledge gap (§2.2), but the retriever does not
    apply that line.
  - **[SMELL] Strict language filter, no fallback:** a Hindi query
    only matches Hindi chunks (L69). The KB is balanced 20/20
    today, but any topic documented in one language only is
    invisible to the other. Category filter values must match
    manifest spelling (`drivers_license`, not the catalog's
    `driver_license`) or results silently empty.
  - **[SMELL] Per-call client construction** (L59) adds connection
    setup to every voice turn; clients are cheap-ish but not free,
    and there is no caching/`lru_cache` as in the dashboard.
    `match.metadata` is assumed non-None (L85–88) — true for
    indexes built by `embed.py`, a crash otherwise.
  - **[BUG, minor] TTS formatter vs its docstring:** it claims to
    convert "digits to words for natural speech" (L125) — no such
    code exists; fees/dates are read as digits. Sentence
    truncation splits on `[.!?]` (L155), so abbreviations/decimals
    (`Rs. 1,500`, `Dr.`) create false sentence boundaries and can
    cut the answer early, while Hindi `।` is not a delimiter, so
    Hindi answers are never truncated to 3 sentences. Stripping
    parentheticals >30 chars (L144) and measurements (L142) can
    remove conditions citizens actually need (photo size is the
    classic example the regex targets).
  - **[SMELL]** `import re` inside the function (L131) on every
    call — harmless, but inconsistent with module style.

---

# Part 4 — Cross-cutting findings

1. **Authentication exists, authorisation does not.** `auth.py`
   verifies identity but issues no token/session credential;
   `services.py`, `twilio_webhook.py`, and the dashboard all trust
   bare sequential ids / phone numbers / URL knowledge. The
   security boundary is purely "who can reach the port" — true for
   a mock, and the single most important thing to change before
   any real citizen data touches this code. (§1.4–§1.7, §2.2)
2. **PII discipline is uneven.** Raw Aadhaar is never stored
   (good), last names are masked to initials in profiles (good),
   guest logs omit questions (good) — but the webhook logs DOB +
   last-4 (§1.4), Twilio logs full phone numbers (§1.7), the
   retriever logs query text (§3.5), insights sends citizen
   queries to OpenAI (§2.3), and the audit log stores the Aadhaar
   hash itself (§1.4). The stated policy ("No raw PII in logs")
   is not uniformly kept.
3. **Import-time side effects everywhere:** `api/models.py`
   (dotenv + engine), `rag/embed*.py` / `retriever.py` (dotenv +
   env-frozen index names), `dashboard/app.py` (engine + page
   config + CSS). Configuration is captured at first import;
   tests and CLIs must set env before importing, and the
   dashboard's missing `load_dotenv` (§2.2) is a direct
   consequence of this pattern being applied inconsistently.
4. **Duplication with drift:** `normalize_database_url` ×2,
   `hash_aadhaar` ×2, `Chunk` + chunk constants ×2, embed/upsert
   pipeline ×2, fee schedule ×3 (catalog, seed constant, seed
   notes), `driver_license` vs `drivers_license` naming. Each
   copy is currently consistent enough to work; none is protected
   against the next edit.
5. **Schema evolution by reader-side guards.** `create_all`
   never migrates (§1.3); the dashboard checks for optional
   columns (§2.2) while other readers (`page_logs`, `insights.py`)
   assume them and crash (§2.2–§2.3). One migration mechanism
   (even a hand-rolled `ALTER TABLE … ADD COLUMN IF NOT EXISTS`
   in `init_db`) would retire a class of bugs.
6. **Mock elements that look real:** handoff `transferred=True`
   + queue position 3 (§1.6), webhook auth that only recognises
   seed citizens (§1.4), ElevenLabs-docs index with no source
   documents (§3.4), dashboard resolution rate (§2.2). Each is
   defensible in a demo; each will mislead the first person who
   trusts the output without reading the code — this document is
   partly a map of those spots.
7. **Dead code inventory:** `mask_aadhaar` import (`auth.py:22`),
   `datetime/timezone` import (`services.py:14`), `latest_app`
   query (`twilio_webhook.py:59–64`), `FEE_SCHEDULE_INR` +
   `Base`/`engine` imports (`seed_data.py:18,39–44`), `datetime`
   import (`insights.py:14`), stale comments
   (`dashboard/__init__.py`, `rag/__init__.py`, `handoff.py:5`,
   `app.py:4–12`). Small, but together they signal where the code
   and its documentation have drifted apart.
8. **What is genuinely solid:** deterministic chunk ids +
   idempotent upserts; generic-401 webhook failures; audit
   logging on the two main auth paths; FK-safe seed reset order
   with analytics preservation; slot generation honouring office
   hours/weekends/booked set; dashboard column guards on the
   Node Details page; honest "Mock government backend" labelling
   in `api/server.py`. The bones are demo-appropriate; the gaps
   above are the distance to production.
