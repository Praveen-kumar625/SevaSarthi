# BYOK — citizen's own API key

Status: implemented 26 Dec 2026 (this cycle). No push/deploy in this cycle.
Idea (Praveen): like AURORA, the user may paste their own cloud API key
so chat usage is billed to their account instead of the server's key.

## Decision

Key-only BYOK for the browser chat surfaces:

- The citizen pastes an **OpenAI API key** in a settings section
  (Hindi/English). It is saved **only in that browser's localStorage**
  under `sevasarthi_byok_key`, shown masked (last 4 only), with a
  clear button and a plain warning (see Risks).
- Each chat request sends it as the **`X-User-Api-Key` header** —
  never in the JSON body, chat history, URL, or analytics.
- The backend validates the format, binds the key to that one
  request, uses it for the LLM calls of that request, then drops it.
  **The server never stores, logs, caches, or returns the key.**
- No header = today's behaviour: the server `OPENAI_API_KEY` is used.
- Rate limits are unchanged (20 chat messages/minute/IP guard plus
  the global limiter). BYOK does not buy a higher limit.

Deliberately **not** offered: user-chosen model or base URL.

- Model stays the server default (`gpt-4o` in graph nodes,
  `gpt-4o-mini` in the Level 1 fallback). A user-picked model is a
  billing surprise and can break node prompts tuned for one model.
- A user-picked base URL would make the server call an arbitrary
  address with the citizen's key attached — an SSRF hole and a key
  exfiltration route. That also means "OpenAI-compatible" providers
  other than OpenAI itself do **not** work yet; the UI honestly says
  "Your OpenAI API key". Supporting another provider later needs a
  server-side allowlist of provider base URLs, not free text.

## How the LLM was wired before (analysis)

- `agent/nodes/utils.py::get_llm(temperature)` lazily created and
  cached one `ChatOpenAI(model="gpt-4o", temperature=...)` per
  temperature; the key came implicitly from env `OPENAI_API_KEY`.
  No base_url anywhere.
- Call sites (all sync nodes, unchanged by this cycle):
  `intent_classify`, `service_router`, `faq_answer`, `escalate` (x2).
- `agent/server.py` chat endpoint (`POST /v1/chat/completions`)
  streams SSE from `graph.ainvoke(...)`; the Level 1 circuit-breaker
  fallback called `AsyncOpenAI()` directly (env key).
- Frontends (`frontend-app/src/api.ts`, `frontend/index.html`) posted
  `{messages, stream, elevenlabs_extra_body}` with no key header.

## Flow now

1. Settings UI (`frontend-app/src/App.tsx` + `src/byok.ts`, and the
   same section in static `frontend/index.html`): masked password
   input (`autocomplete=off`), save/clear, saved state as `••••1234`.
   The full key is never rendered back into the page or React state;
   `api.ts` reads localStorage at request time.
2. `streamChat` / static `send()` add `X-User-Api-Key` when a valid
   key is saved. CORS `allow_headers` includes it for a separately
   hosted frontend.
3. Endpoint validates via `validate_user_api_key`
   (`agent/nodes/utils.py`): absent/blank = server key; otherwise
   10–300 chars, no whitespace/quotes/semicolons, else HTTP 422 with
   a Hindi/English message that never echoes the value. The frontend
   maps that 422 to its own localised "check your key" message.
4. The validated key is bound with a **contextvar**
   (`set_user_api_key`) for exactly the life of the response stream
   and reset in a `finally` (also on disconnect). Threading the key
   through graph state was rejected as invasive: every node signature
   and the state schema would carry a secret, and state can be
   checkpointed/logged. Contextvars were verified to propagate
   through LangGraph's sync-node executor and to stay isolated
   between concurrent requests (`tests/test_byok.py`).
5. `get_llm(temperature, api_key=None)` precedence: explicit
   argument > BYOK contextvar > server env. A user key builds a
   **fresh client per call and is never put in `_llm_cache`** — the
   cache would retain one citizen's secret in process memory and
   could serve it to another citizen. Server-key clients keep the
   existing cache. The Level 1 fallback likewise uses
   `AsyncOpenAI(api_key=user_key)` for that request only.
6. Logging: the request log records only `byok=yes|no`. When a user
   key is present, provider/graph errors are logged by exception
   type only, never the provider message (which can echo key
   fragments). Defence in depth: `agent/tools/pii.py` redaction now
   also masks `sk-...` keys and `X-User-Api-Key:` / `api_key=` /
   `Authorization: Bearer ...` forms in full (not even last 4), so
   the existing `PIIRedactionFilter` covers accidental logging.
7. If the provider rejects the citizen's key (401), the citizen gets
   a plain Hindi/English "your API key was not accepted…" message,
   and the failure is **not** counted against the shared circuit
   breaker — one bad personal key must not degrade everyone else.
   Other failures keep today's behaviour.

Scope limits, honestly:

- Browser chat only. The ElevenLabs voice path does not send this
  header, so voice calls keep using the server key.
- RAG/embeddings (Pinecone) and ElevenLabs are untouched; BYOK
  covers the OpenAI chat calls only.
- A key with no `gpt-4o` access or no balance will fail at the
  provider; the citizen sees the rejected/failed message above.
- The key transits our server (it must, to call the provider from
  the graph). BYOK here means "your billing, your key, not stored",
  not "the server never sees it". The UI warning says the key is
  sent with the chat request so the server can call the provider.

## Risks (also shown to the citizen, in short)

- **XSS / localStorage**: any script running on the page origin can
  read localStorage. Mitigations today: no third-party scripts on
  the citizen page, React/static text rendering (no HTML injection
  of chat content), security headers. Residual risk remains — this
  is why the warning says use a limited key with a spending cap.
  `sessionStorage` was considered; it only narrows the window to
  the tab session and forces re-pasting every visit. localStorage
  with a clear button was kept for usability, with the warning.
- **Shared device**: the next person on the same browser profile
  inherits the saved key. Warning + clear button; masked display so
  the key is not shoulder-surfed in full.
- **Provider billing**: usage, including retries and the Level 1
  fallback, bills the citizen's account. Spending cap advice is in
  the UI. Rate limits still apply, which bounds runaway cost from
  this page, but a stolen key can be spent elsewhere — cap matters.
- **Key scope**: an OpenAI key is usually account-wide, not
  per-app. Advise a project/restricted key where the provider
  offers one.
- **Server trust**: the key passes through server memory for one
  request. It is not persisted (no DB/file/cache), not logged
  (type-only errors + redaction), and not returned. A compromised
  server could still intercept live keys — true of any BYOK proxy
  design; direct browser-to-provider calls were rejected because
  the LangGraph agent, tools, and prompts live server-side.

## Alternatives rejected

- **Store keys server-side per citizen account**: creates a secret
  vault we must protect forever; no citizen account system exists
  for the public chat. Rejected.
- **Key in request body / graph state**: bodies and state get
  logged, checkpointed, and echoed far more easily than a header
  bound to a contextvar. Rejected.
- **User base_url / model fields**: SSRF + billing surprise (above).
- **Caching per-user clients**: retains secrets, cross-user leak
  risk. Rejected; client construction is cheap next to an LLM call.
- **Validating the key with a provider call on save**: spends the
  citizen's quota, adds a key-handling endpoint, and still cannot
  prove balance/model access. Format check + honest 401 message
  instead.

## Evidence (this cycle)

- Backend: `tests/test_byok.py` — 32 passed (validation without
  echo, precedence, no-cache, contextvar isolation + LangGraph sync
  node propagation, redaction incl. logging filter, endpoint
  header/no-header/malformed/rejected-key/circuit-breaker behaviour
  with a fake graph; fictional keys only, no network).
- Neighbouring suites still green: `tests/test_logging.py`,
  `tests/test_pii_citation.py`, `tests/test_citizen_guard.py` —
  51 passed.
- Frontend-app: `src/byok.test.ts` + existing `src/sse.test.ts` —
  20 passed; `npm run build` succeeds. Note: bare `npm test` also
  collects `e2e/citizen.spec.ts` (Playwright) and fails collection —
  pre-existing, unrelated to BYOK (no vitest include config).
- Static page: inline JS passes `node --check`; same storage name,
  header, validation regex, and Hindi/English strings as the app.

Files touched: `agent/nodes/utils.py`, `agent/tools/pii.py`,
`agent/server.py` (CORS header, validation, stream context binding,
Level 1 key, error handling), `frontend-app/src/byok.ts` (new),
`frontend-app/src/byok.test.ts` (new), `frontend-app/src/api.ts`,
`frontend-app/src/i18n.ts`, `frontend-app/src/App.tsx`,
`frontend/index.html`, `tests/test_byok.py` (new), this file.
