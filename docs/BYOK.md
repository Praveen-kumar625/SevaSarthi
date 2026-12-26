# BYOK — citizen's own API key

Status: implemented 26 Dec 2026; multi-provider picker added
27 Dec 2026. Idea (Praveen): like AURORA, the user may paste their
own cloud API key so chat usage is billed to their account instead
of the server's key — not only OpenAI, also Google, Claude etc.,
same to same like AURORA.

## Decision

Provider + key BYOK for the browser chat surfaces:

- The citizen picks a provider — **OpenAI, Google Gemini,
  Anthropic Claude or OpenRouter** (same choices as AURORA's
  settings picker) — and pastes that provider's API key in a
  settings section (Hindi/English). Key and provider are saved
  **only in that browser's localStorage** under
  `sevasarthi_byok_key` / `sevasarthi_byok_provider`, shown masked
  (provider name + last 4 only), with a clear button that removes
  both and a plain warning (see Risks). A key saved before the
  picker existed has no provider stored and still means OpenAI.
- Each chat request sends them as the **`X-User-Api-Key` and
  `X-User-Api-Provider` headers** — never in the JSON body, chat
  history, URL, or analytics.
- The backend validates the format, binds the key to that one
  request, uses it for the LLM calls of that request, then drops it.
  **The server never stores, logs, caches, or returns the key.**
- No header = today's behaviour: the server `OPENAI_API_KEY` is used.
- Rate limits are unchanged (20 chat messages/minute/IP guard plus
  the global limiter). BYOK does not buy a higher limit.

Deliberately **not** offered: user-chosen model or base URL.

- Model stays the server default per provider (`BYOK_PROVIDERS` in
  `agent/nodes/utils.py`): OpenAI `gpt-4o` (Level 1 fallback
  `gpt-4o-mini`), Google Gemini `gemini-3-flash-preview`, Anthropic
  Claude `claude-haiku-4-5-20251001`, OpenRouter
  `deepseek/deepseek-chat` — the last three follow AURORA's
  `PROVIDER_INFO` defaults. A user-picked model is a billing
  surprise and can break node prompts tuned for one model.
- A user-picked base URL would make the server call an arbitrary
  address with the citizen's key attached — an SSRF hole and a key
  exfiltration route. Instead each provider's own
  OpenAI-compatible endpoint is fixed in the server allowlist
  (Gemini `generativelanguage.googleapis.com/v1beta/openai/`,
  Anthropic `api.anthropic.com/v1/`, OpenRouter
  `openrouter.ai/api/v1`), so a key can only ever be sent to the
  provider the citizen picked. Unknown provider = HTTP 422.
  Friendly aliases `google`/`claude` are accepted server-side.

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
   same section in static `frontend/index.html`): provider selector
   (OpenAI / Google Gemini / Anthropic Claude / OpenRouter), masked
   password input (`autocomplete=off`), save/clear, saved state as
   provider name + `••••1234`.
   The full key is never rendered back into the page or React state;
   `api.ts` reads localStorage at request time.
2. `streamChat` / static `send()` add `X-User-Api-Key` +
   `X-User-Api-Provider` when a valid key is saved. CORS `allow_headers` includes it for a separately
   hosted frontend.
3. Endpoint validates via `validate_user_api_key` +
   `validate_user_api_provider` (`agent/nodes/utils.py`):
   absent/blank key = server key (provider ignored); otherwise
   10–300 chars, no whitespace/quotes/semicolons, provider must be
   on the allowlist (absent provider = OpenAI), else HTTP 422 with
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
5. `get_llm(temperature, api_key=None)` routes by the bound
   provider's allowlisted model/base_url. Precedence: explicit
   argument > BYOK contextvar > server env. A user key builds a
   **fresh client per call and is never put in `_llm_cache`** — the
   cache would retain one citizen's secret in process memory and
   could serve it to another citizen. Server-key clients keep the
   existing cache. The Level 1 fallback likewise uses the same
   provider config (`AsyncOpenAI(api_key, base_url)` + fallback
   model) for that request only.
6. Logging: the request log records only `byok=<provider|no>`
   (provider id is not a secret). When a user
   key is present, provider/graph errors are logged by exception
   type only, never the provider message (which can echo key
   fragments). Defence in depth: `agent/tools/pii.py` redaction now
   also masks `sk-...` / `AIza...` keys and `X-User-Api-Key:` / `api_key=` /
   `Authorization: Bearer ...` forms in full (not even last 4), so
   the existing `PIIRedactionFilter` covers accidental logging.
7. If the provider rejects the citizen's key (401/403, or Gemini's
   400 "API key not valid"), the citizen gets
   a plain Hindi/English "your API key was not accepted…" message,
   and the failure is **not** counted against the shared circuit
   breaker — one bad personal key must not degrade everyone else.
   Other failures keep today's behaviour.

Scope limits, honestly:

- Browser chat only. The ElevenLabs voice path does not send this
  header, so voice calls keep using the server key.
- RAG/embeddings (Pinecone) and ElevenLabs are untouched; BYOK
  covers the chat LLM calls only, whichever provider was picked.
- A key with no access to the provider's default model, or no
  balance, will fail at the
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
- **Key scope**: a provider key is usually account-wide, not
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
