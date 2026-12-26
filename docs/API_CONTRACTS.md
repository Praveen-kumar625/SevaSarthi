# API Contracts
## GET / and GET /citizen
Returns frontend/index.html, citizen chat page.
## GET /health
Returns status, agent, degradation_level, consecutive_failures.
## POST /v1/chat/completions and /chat/completions
Request JSON: messages array of {role: user|assistant|system, content string}, optional stream, optional elevenlabs_extra_body {language: en|hi, conversation_id string}. Limits: 1-40 messages, each content max 4000 chars, at least one non-empty user message, 20 requests/minute/IP. Response: text/event-stream SSE chunks, data: JSON with choices[0].delta.content, ending data: [DONE]. Errors: 422 invalid message/history, 429 too many messages.
Auth: public callers cannot assert auth/profile/system messages — they are ignored/stripped. Only a caller sending `X-SevaSarthi-Trusted: $TRUSTED_CLIENT_SECRET` (server-side voice provider, never a browser) may assert them; without the secret every caller is public/unauthenticated.
BYOK: optional `X-User-Api-Key` + `X-User-Api-Provider` headers carry the citizen's own key and chosen provider (openai/gemini/anthropic/openrouter, server allowlist) for this request only (browser chat; format/provider validated, malformed = 422 without echoing the value, never stored/logged/cached/returned, rate limits unchanged, no user-chosen model/base URL; key without provider = OpenAI). Absent key header = server `OPENAI_API_KEY`. See docs/BYOK.md.
Citation gate (behaviour, not a field): FAQ answers pass a deterministic citation gate — digit claims (fees/dates/numbers) unsupported by retrieved sources are replaced with an unverified-figure reply. Word-written numbers are not checked. See docs/ARCHITECTURE.md.
## Existing service APIs
Auth: POST /auth/verify/aadhaar, /auth/verify/webhook, /auth/verify/app-ref. Knowledge-based checks against seed/demo citizens; no credential or token is issued, so "authenticated" is conversational state only (docs/AUTH_DESIGN.md).
Citizen-record endpoints (GET /applications/{ref}, GET /applications?citizen_id=, POST/GET/DELETE /appointments..., GET /documents/{citizen_id}, POST /documents/request) require `X-SevaSarthi-Trusted` when `TRUSTED_CLIENT_SECRET` is set; when unset they answer only in explicit `SEVASARTHI_DEMO_MODE=true`, else 403. Agent nodes send the header server-side. DELETE /citizens/{id} (erasure) always requires the secret; demo mode never authorises it.
Open (no citizen data): GET /services, GET /appointments/slots/{service_type}, POST /guest/info, POST /handoff. Handoff body: session_id, reason, language, summary (only its length is stored/logged), plus structured packet fields current_intent, completed_intents, authenticated (flag only, no citizen_id). Response is always transferred: false with queue_position: null — no operator queue exists behind this demo; it records an audit row only.
These are demo APIs, not official government integrations.
