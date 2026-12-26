# Static citizen page (fallback)

`index.html` is the single-file, no-build citizen chat page served
same-origin at `/citizen` (and `/`) by `agent/server.py`. It talks to
the relative `/v1/chat/completions` endpoint, so it keeps working
wherever the backend itself is served, with no separate hosting,
build step or external requests.

The primary citizen frontend is `../frontend-app/` (React). This page
is a fallback, not a second product: when behaviour or wording
changes there, mirror the critical parts here.

## Canonical strings

`../frontend-app/src/i18n.ts` is the source of truth for user-facing
strings (demo disclaimer, greeting, shortcuts, error/limit/timeout/
offline/retry messages, Hindi translations). The copies in
`index.html` must match it. Cycle 11 (26 Dec 2026) synced: language
change keeps the conversation and translates the UI, disclaimer and
shortcut labels; 60-second request timeout; offline check; retry
button after a failed send; empty stream treated as an error with
retry instead of stored as the assistant's reply; chat region
`aria-live="off"` with status announcements only.

## Known remaining drift (accepted for the fallback)

- No stop-streaming button, skip link, favicon or web manifest.
- Emoji mic/speaker icons instead of Lucide icons.
- Voice reply speaks the raw answer text (no markdown/URL cleaning).
- No automated tests for this page; frontend-app has Playwright E2E.
  Check changes here by loading `/citizen` from a local backend and
  by the grep checks recorded in `docs/TEST_RESULTS.md`.

If a future change cannot be mirrored here cheaply, say so in this
file rather than letting the fallback silently rot.
