# SevaSarthi Citizen Frontend v2

Vite + React + TypeScript + Tailwind + Lucide. Hand-rolled streaming chat
to the existing FastAPI `POST /v1/chat/completions` endpoint, browser
Web Speech API for Hindi/English voice in and out. The static page in
`../frontend/` remains the same-origin fallback served at `/citizen`.

## Run locally

```bash
# terminal 1: backend (from repo root, keys in .env)
uvicorn agent.server:app --reload --port 8000

# terminal 2: frontend
cd frontend-app
npm install
npm run dev        # http://localhost:5173, /v1 proxied to the backend
```

Build: `npm run build` (type-checks, then bundles into `dist/`).
Preview the build: `npm run preview`.

## Configuration

- `VITE_API_BASE_URL` — backend origin for a separately hosted build
  (for example Cloudflare Pages). Leave empty for same-origin serving.
  Build-time only, and never put secrets in `VITE_*` variables.
- `VITE_DEV_BACKEND_URL` — dev-server proxy target, default
  `http://127.0.0.1:8000`.
- Backend side: when hosting separately, set `CITIZEN_FRONTEND_ORIGINS`
  on the backend to the exact frontend origin(s), comma-separated.

## Honest limits

- Voice recognition/synthesis support varies by browser; best in
  Chrome/Edge. Text chat always works.
- Demo only: not an official government service, no real citizen data,
  never asks for real Aadhaar, OTP, PIN or bank details.
