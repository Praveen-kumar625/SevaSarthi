# Demo resilience — Docker / Ollama fallback note (cycle 22)

Goal (research report section 10, item 5): the demo must survive a
dead network, a cold hosted backend, or a missing API key without
faking answers. What exists today, honestly separated from what is
only staged.

## Works today

1. **One-command local stack**: `docker compose up backend dashboard`
   (`docker-compose.yml`, cycle 22) — stock `python:3.12-slim`, repo
   mounted, seed data loaded, backend on :8080 (citizen page at
   `/citizen`), dashboard on :8501. No secrets in the compose file;
   `SEVASARTHI_DEMO_MODE` defaults to `true` for the local demo and
   real keys are passed from the shell only. First start installs
   `requirements.txt`, so pre-warm the stack before presenting —
   a cold `pip install` on venue Wi-Fi is the failure this avoids.
2. **Static fallback page**: the same-origin `/citizen` page and
   `frontend/index.html` need no build step and no external requests
   (system/Devanagari font fallback by design).
3. **Key-free honesty paths**: with no LLM key or Pinecone down,
   FAQ returns the plain no-information reply instead of crashing
   (cycles 13–14); the grounded pack (`data/grounded_pack.json`)
   still supplies cited context and the passport-fee conflict reply
   without any network call.
4. **Mocked journeys**: Playwright E2E intercepts SSE with a mock
   backend (28/28, cycle 15), so the full citizen flow can be shown
   offline; screenshots in `docs/screenshots/` are the last resort.
5. **Pre-warmed hosted backup**: Render services sleep on the free
   tier (~50s first load) — open the dashboard and backend health
   URL before the session, per `docs/DEMO_SCRIPT.md` preflight.

## Staged, not working yet — do not claim it

- **Ollama fallback**: `docker compose --profile fallback up ollama`
  starts a local Ollama on :11434 with a persistent model volume,
  but `agent/nodes/utils.py` `get_llm()` has no `base_url`/Ollama
  wiring today (user-chosen model/base_url are deliberately not
  accepted, for BYOK safety). Wiring it needs a server-side-only
  env switch (for example `SEVASARTHI_LLM_BASE_URL`) plus a pulled
  Hindi-capable model and a quality check — none of that is done,
  so the demo must not promise offline LLM answers.
- **Canned-answer mode**: no scripted reply set exists; the honest
  offline story is items 2–4 above, not pre-recorded answers
  presented as live.

## Demo-day order of fallback

Hosted backend (pre-warmed) → local compose stack → static
`/citizen` + mocked E2E walkthrough → screenshots. At every step,
say which layer is running; never present a mock or screenshot as
a live answer.
