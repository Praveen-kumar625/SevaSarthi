# BYOK — citizen's own API key

Status: implemented 26 Dec 2026; multi-provider picker added
27 Dec 2026; extended the same day to every AURORA provider that
can honestly work as public BYOK (DeepSeek, Groq, Azure AI
Foundry, OpenAI-compatible, Ollama). Idea (Praveen): like AURORA,
the user may paste their own cloud API key so chat usage is
billed to their account instead of the server's key — not only
OpenAI, also Google, Claude etc., same to same like AURORA.

## Decision

Provider + key BYOK for the browser chat surfaces, in two kinds:

**Fixed providers** — the citizen picks a provider and pastes
that provider's key. Endpoint and model are fixed in the server
allowlist (`BYOK_PROVIDERS` in `agent/nodes/utils.py`), so the key
can only ever be sent to the provider the citizen picked. A
citizen-supplied endpoint/model header for a fixed provider is
refused (HTTP 422), not silently honoured.

| Provider id | Label | Model | Endpoint (server-fixed) |
| --- | --- | --- | --- |
| `openai` | OpenAI | `gpt-4o` (Level 1 fallback `gpt-4o-mini`) | OpenAI default |
| `gemini` | Google Gemini | `gemini-3-flash-preview` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| `anthropic` | Anthropic Claude | `claude-haiku-4-5-20251001` | `https://api.anthropic.com/v1/` |
| `openrouter` | OpenRouter | `deepseek/deepseek-chat` | `https://openrouter.ai/api/v1` |
| `deepseek` | DeepSeek | `deepseek-chat` | `https://api.deepseek.com` |
| `groq` | Groq | `llama-3.3-70b-versatile` | `https://api.groq.com/openai/v1` |

Model defaults follow AURORA's `PROVIDER_INFO`; OpenAI keeps
SevaSarthi's tuned `gpt-4o` / `gpt-4o-mini` pair.

**Custom-endpoint providers** — these have no single public
endpoint (the citizen's own Azure resource, gateway, or Ollama
host), so the citizen also supplies an endpoint base URL and
optionally a model:

| Provider id | Label | Default model | Endpoint | Key |
| --- | --- | --- | --- | --- |
| `azure_foundry` | Azure AI Foundry | `mistral-large-latest` | citizen's `https://<resource>.services.ai.azure.com/openai/v1` (required) | required |
| `openai_compatible` | OpenAI-compatible (custom) | `custom-model` | citizen's public https gateway (required) | optional |
| `ollama` | Ollama (custom endpoint) | `gemma3:4b` | citizen's public https Ollama host (required) | optional |

Honest limit, stated in the UI in Hindi and English: AURORA's
local defaults (`http://localhost:8080/v1` for
OpenAI-compatible, `http://localhost:11434` for Ollama) **cannot
work here**. SevaSarthi's backend runs on a public Render
server, so `localhost` would mean the Render box, not the
citizen's machine. The citizen must expose a public https
endpoint first (a tunnel, hosted gateway, or cloud VM) and paste
that address. Localhost/private addresses are refused by the
server, not merely warned about.

Normalisations the server applies to a custom endpoint (so
AURORA-shaped values paste cleanly): trailing slash dropped; a
pasted `.../chat/completions` suffix dropped; Azure
`.../openai/v1/responses` (AURORA's form) becomes
`.../openai/v1` and a bare Azure resource host gains
`/openai/v1`; a bare Ollama host gains `/v1` (Ollama's
OpenAI-compatible path). The client then appends
`/chat/completions` as usual.

When no key is supplied for a key-optional provider, the server
binds a fixed non-secret sentinel (`sevasarthi-no-key`) because
the OpenAI client refuses an empty key; Ollama and keyless
gateways ignore the Authorization header.

Common rules for both kinds:

- Settings live **only in that browser's localStorage**
  (`sevasarthi_byok_key`, `sevasarthi_byok_provider`,
  `sevasarthi_byok_base_url`, `sevasarthi_byok_model`), shown
  masked (provider name + last 4 of the key; endpoint/model are
  not secrets and may be shown), with a clear button that removes
  all four and a plain warning (see Risks). A key saved before
  the picker existed has no provider stored and still means
  OpenAI. Friendly aliases `google`/`claude`/`azure`/`foundry`/
  `custom` are accepted server-side.
- Each chat request sends them as the **`X-User-Api-Key`,
  `X-User-Api-Provider`, `X-User-Api-Base-Url` and
  `X-User-Api-Model` headers** (only the ones that apply) —
  never in the JSON body, chat history, URL, or analytics.
- The backend validates everything, binds the values to that one
  request, uses them for the LLM calls of that request, then
  drops them. **The server never stores, logs, caches, or returns
  the key** (endpoint/model are not logged either).
- No BYOK headers (or a provider name alone) = today's behaviour:
  the server `OPENAI_API_KEY` is used.
- Rate limits are unchanged (20 chat messages/minute/IP guard plus
  the global limiter). BYOK does not buy a higher limit.

## Custom endpoints and SSRF

A citizen-supplied base URL makes the server call an address the
citizen chose, with their key attached. That is the point of the
feature, but it must never reach this server, a cloud metadata
service, or anything non-public. Server-side validation
(`validate_user_api_base_url` in `agent/nodes/utils.py`; the
frontends mirror it for fast feedback, minus DNS):

- **https only**, length-capped, no whitespace/control/backslash;
- **no embedded credentials, query string, or fragment**, no
  `;`/`%`/double-slash in the path;
- host is a **public FQDN or globally routable IP literal**:
  `localhost`, `*.local`/`*.internal`/`*.lan`-style names,
  single-label intranet names, trailing-dot/underscore/non-ASCII
  hosts, and non-canonical IP spellings (`2130706433`,
  `0x7f000001`, `0177.0.0.1`) are refused; private, loopback,
  link-local (including metadata `169.254.169.254`), CGNAT,
  multicast, reserved and documentation IPs are refused;
- a hostname must **resolve via DNS only to globally routable
  addresses** (checked in a threadpool so the event loop never
  blocks; unresolvable = refused, fail-closed);
- **Azure hosts must end in `.services.ai.azure.com` or
  `.openai.azure.com`** (lookalikes such as
  `...azure.com.evil.com` are refused);
- port is 443 or ≥ 1024 (no probing privileged services; Azure
  443 only);
- **redirects are refused at call time**: custom-provider clients
  (graph and Level 1 fallback) are built with
  `follow_redirects=False, trust_env=False`, so a public URL
  cannot bounce the server to an internal address and no
  environment proxy reroutes the call;
- model ids are regex/length-checked (1–128 chars of model-id
  characters, including `/` and `:` for `gemma3:4b`-style ids).

Residual risk, honestly: DNS is checked at validation time and
resolved again by the HTTP client, so a hostile DNS answer could
in theory change between the two (rebinding). Pinning the checked
IP would break TLS SNI/certificate verification for named hosts.
The checks still stop the practical routes: literal internal
hosts, names resolving internal, Azure suffix abuse, redirect
hops, and privileged-port probing. A citizen can still point the
server at any *public* https endpoint — that is the feature, and
the chat content/key sent there are their own.

## AURORA providers that are not public BYOK

Three AURORA entries are deliberately **not** offered, and are
not faked with a picker entry that cannot work:

- **`claude_cli`** runs a local CLI binary on the user's own
  machine. A public web server has no citizen CLI to run, and
  running arbitrary citizen binaries server-side would be remote
  code execution by design. Not BYOK.
- **`chatgpt`** is an OAuth sign-in session, not an API key a
  citizen can paste. Holding citizens' OAuth sessions server-side
  would need an account system, token storage and refresh
  handling that SevaSarthi deliberately does not have (see
  Alternatives), and would put a reusable account credential —
  far broader than a capped API key — through this server.
- **`agent`** is AURORA's no-model mode; there is no provider,
  key, or endpoint to bring. SevaSarthi's equivalent is simply
  not saving anything, which uses the server key.

Sending any of these provider ids to the chat endpoint is an
unknown-provider 422, same as any other unlisted value.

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
   (all nine providers), masked password input
   (`autocomplete=off`), and — only for the three custom
   providers — endpoint base URL + optional model fields with the
   public-https/localhost note in Hindi/English. Save/clear;
   saved state as provider name + `••••1234` (+ endpoint/model).
   The full key is never rendered back into the page or React
   state; `api.ts` reads localStorage at request time.
2. `streamChat` / static `send()` add the applicable
   `X-User-Api-*` headers when a valid config is saved. CORS
   `allow_headers` includes all four for a separately hosted
   frontend.
3. Endpoint validates via `validate_byok_request`
   (`agent/nodes/utils.py`, run in a threadpool because custom
   endpoints need a DNS check): absent everything = server key;
   otherwise key format (10–300 chars, no whitespace/quotes),
   provider allowlist, fixed-vs-custom header rules, model regex,
   and the SSRF rules above. Any failure is HTTP 422 with a
   Hindi/English message that never echoes the supplied values.
   The frontend maps that 422 to its own localised "check your
   provider, key, endpoint and model" message.
4. The validated values are bound with **contextvars**
   (`set_user_api_key`) for exactly the life of the response stream
   and reset in a `finally` (also on disconnect). Threading the key
   through graph state was rejected as invasive: every node signature
   and the state schema would carry a secret, and state can be
   checkpointed/logged. Contextvars were verified to propagate
   through LangGraph's sync-node executor and to stay isolated
   between concurrent requests (`tests/test_byok.py`).
5. `get_llm(temperature, api_key=None)` routes by the bound
   provider's effective model/base_url. Precedence: explicit
   argument > BYOK contextvar > server env. A user key builds a
   **fresh client per call and is never put in `_llm_cache`** — the
   cache would retain one citizen's secret in process memory and
   could serve it to another citizen. Server-key clients keep the
   existing cache. The Level 1 fallback likewise uses the same
   effective config (`AsyncOpenAI(api_key, base_url)` + fallback
   model; for custom providers the citizen's model) for that
   request only, with the same no-redirect rule.
6. Logging: the request log records only `byok=<provider|no>`
   (provider id is not a secret; endpoint/model are not logged).
   When a user key is present, provider/graph errors are logged by
   exception type only, never the provider message (which can echo
   key fragments). Defence in depth: `agent/tools/pii.py` redaction
   masks `sk-...` / `AIza...` / `gsk_...` keys and
   `X-User-Api-Key:` / `api_key=` / `Authorization: Bearer ...`
   forms in full (not even last 4), so the existing
   `PIIRedactionFilter` covers accidental logging.
7. If the provider rejects the citizen's key (401/403, Gemini's
   400 "API key not valid", Azure's invalid-subscription-key
   message), the citizen gets a plain Hindi/English "your API key
   was not accepted…" message, and the failure is **not** counted
   against the shared circuit breaker — one bad personal key must
   not degrade everyone else. Other failures keep today's
   behaviour.

Scope limits, honestly:

- Browser chat only. The ElevenLabs voice path does not send these
  headers, so voice calls keep using the server key.
- RAG/embeddings (Pinecone) and ElevenLabs are untouched; BYOK
  covers the chat LLM calls only, whichever provider was picked.
- A key with no access to the provider's default model, or no
  balance, will fail at the provider; the citizen sees the
  rejected/failed message above. For custom providers the citizen
  can name a model they do have access to.
- The key transits our server (it must, to call the provider from
  the graph). BYOK here means "your billing, your key, not stored",
  not "the server never sees it". The UI warning says the key is
  sent with the chat request so the server can call the provider.
- A custom endpoint sees the chat content sent to it, like any
  provider. The citizen chooses it; the UI note says the endpoint
  must be a public https address our server can reach.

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
  inherits the saved key/endpoint. Warning + clear button; masked
  display so the key is not shoulder-surfed in full.
- **Provider billing**: usage, including retries and the Level 1
  fallback, bills the citizen's account. Spending cap advice is in
  the UI. Rate limits still apply, which bounds runaway cost from
  this page, but a stolen key can be spent elsewhere — cap matters.
  A citizen-chosen model can cost more than the default; it is
  their account and their explicit choice.
- **Key scope**: a provider key is usually account-wide, not
  per-app. Advise a project/restricted key where the provider
  offers one.
- **Custom endpoint trust**: the citizen's endpoint receives their
  chat and key. A mistyped or hostile endpoint is their choice to
  fix; the server-side SSRF rules above protect the server and
  third parties, not the citizen from their own endpoint.
- **Server trust**: the key passes through server memory for one
  request. It is not persisted (no DB/file/cache), not logged
  (type-only errors + redaction), and not returned. A compromised
  server could still intercept live keys — true of any BYOK proxy
  design; direct browser-to-provider calls were rejected because
  the LangGraph agent, tools, and prompts live server-side.

## Alternatives rejected

- **Store keys server-side per citizen account**: creates a secret
  vault we must protect forever; no citizen account system exists
  for the public chat. Rejected. (This is also why ChatGPT OAuth
  sign-in is not offered.)
- **Key in request body / graph state**: bodies and state get
  logged, checkpointed, and echoed far more easily than a header
  bound to a contextvar. Rejected.
- **Unrestricted user base_url / model**: SSRF + billing surprise.
  Accepted only in the constrained form above: custom providers
  only, public https, DNS-checked, Azure suffix allowlist,
  redirects refused, model regex-checked. Fixed providers still
  refuse both headers outright.
- **Allowing http/localhost endpoints for local Ollama**: cannot
  reach the citizen's machine from Render, and would reopen
  internal-address SSRF. Refused, with the tunnel/gateway route
  explained in the UI instead.
- **Caching per-user clients**: retains secrets, cross-user leak
  risk. Rejected; client construction is cheap next to an LLM call.
- **Validating the key with a provider call on save**: spends the
  citizen's quota, adds a key-handling endpoint, and still cannot
  prove balance/model access. Format check + honest 401 message
  instead.

## Evidence (this cycle)

- Backend: `tests/test_byok.py` — 136 passed (validation without
  echo, precedence, no-cache, contextvar isolation + LangGraph sync
  node propagation, redaction incl. logging filter and Groq keys,
  endpoint header/no-header/malformed/rejected-key/circuit-breaker
  behaviour with a fake graph, all nine providers' registry and
  routing, custom-endpoint acceptance/normalisation, the SSRF
  refusal matrix incl. DNS-resolves-private and unresolvable
  hosts, no-redirect clients; fictional keys only, DNS mocked, no
  network).
- Neighbouring backend suites still green: `tests/test_logging.py`,
  `tests/test_pii_citation.py`, `tests/test_citizen_guard.py` —
  51 passed (187 with `test_byok.py`).
- Frontend-app: `npm test` — 67 passed (23 BYOK); `npm run build`
  succeeds.
- Static page: inline JS passes `node --check`, and its BYOK
  validation/storage/header functions were exercised directly in
  Node (localhost/private/Azure-lookalike refusals, Ollama
  no-key headers). Same storage names, headers, validation rules,
  and Hindi/English strings as the app.

Files touched: `agent/nodes/utils.py`, `agent/tools/pii.py`,
`agent/server.py` (CORS headers, validation, stream context
binding, Level 1 key/endpoint, error handling),
`frontend-app/src/byok.ts`, `frontend-app/src/byok.test.ts`,
`frontend-app/src/api.ts`, `frontend-app/src/i18n.ts`,
`frontend-app/src/App.tsx`, `frontend-app/e2e/citizen.spec.ts`,
`frontend/index.html`, `tests/test_byok.py`, this file, and the
BYOK lines in `docs/API_CONTRACTS.md`, `docs/ARCHITECTURE.md`,
`docs/INTEGRATION_MAP.md`, `docs/DECISION_LOG.md`, `README.md`.
