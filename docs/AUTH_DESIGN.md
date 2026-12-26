# Auth Design — current state and production path (BUG-22 / BUG-24)

Local design note, 26 Dec 2026. No push, no deploy. Nothing here is
live until Praveen approves a push/deploy and sets the env values.

## What exists today (honest)

- **Chat** (`agent/server.py`): public callers cannot assert
  auth/profile/system messages. Only a caller sending
  `X-SevaSarthi-Trusted: $TRUSTED_CLIENT_SECRET` (server-side voice
  provider) may. Without the secret, everyone is public.
- **Citizen service endpoints** (`api/services.py`, cycle 9):
  applications, appointments and documents endpoints that take a
  `citizen_id` / application ref now require the same trusted
  header when `TRUSTED_CLIENT_SECRET` is set. Agent nodes send it
  server-side (`agent/nodes/utils.py: trusted_headers`). If the
  secret is unset, they answer only in explicit demo mode
  (`SEVASARTHI_DEMO_MODE=true`, fictional seed data); otherwise
  403. Public catalog (`/services`) and slot listing stay open:
  they carry no citizen data.
- **Erasure** (`DELETE /citizens/{id}`) is stricter: trusted secret
  always, demo mode never authorises it.
- **Twilio/ElevenLabs personalisation webhook**
  (`api/twilio_webhook.py`, cycle 9): a present
  `X-Twilio-Signature` is validated (HMAC-SHA1 per Twilio's scheme,
  stdlib only). `TWILIO_REQUIRE_SIGNATURE=true` fails closed when
  signature or `TWILIO_AUTH_TOKEN` is missing. Default stays
  permissive for a missing signature because ElevenLabs' JSON
  personalisation webhook may not sign like Twilio form posts —
  confirm with the real provider before flipping it, or the voice
  greeting personalisation breaks.
- **Dashboard** (`dashboard/app.py`, cycle 9): shared-password gate
  when `DASHBOARD_PASSWORD` is set; unset = open with a visible
  warning. Stopgap only, not accounts/SSO.
- **Identity verification** (`api/auth.py`): knowledge-based checks
  (Aadhaar + DOB, app-ref + last name, voice webhook last-4 + DOB +
  father initial). The voice webhook only matches **seed citizens**
  (BUG-24): it re-derives seed Aadhaars because no `last4` column
  exists. A real citizen inserted any other way can never pass it.
  Auth issues **no credential**: "authenticated" is conversational
  state, and service endpoints trust the server-side caller, not
  the citizen. Raw last-4/DOB/father-initial and full phone numbers
  are no longer logged (cycle 9).

## Why this is demo-safe but not production auth

The trusted secret proves "this request came from our backend /
voice provider", not "this citizen owns citizen_id 7". If the
provider template or a node ever mixes up profiles, the API cannot
tell. Knowledge-based checks (DOB, last-4, father's initial) are
weak secrets, there is no server-side attempt lockout
(`attempt_number` is client-supplied), and Aadhaar hashes are
unsalted SHA-256 of a structured number.

## Production design (needs Praveen's decision + real identity source)

1. **Verified identity, not knowledge questions.** OTP to the
   registered mobile (or DigiLocker/UMANG-style verified identity
   where available) before any citizen data is shown. Voice: OTP
   spoken/entered on keypad, or callback to the registered number.
   Keep KBA only as a low-assurance fallback for general info.
2. **Ownership token bound to the thread.** On successful
   verification, mint a short-lived signed token (citizen_id,
   session/thread id, expiry, scope) server-side. Service
   endpoints check token citizen_id == requested citizen_id on
   every call; the trusted secret alone is then only for
   provider-to-backend calls, never a citizen-data bypass.
3. **Fix the seed-only webhook properly.** Store a keyed HMAC of
   the Aadhaar last-4 (server secret as key) at enrolment, or drop
   last-4 matching entirely in favour of OTP. Never re-derive full
   Aadhaars from seed fixtures in a production endpoint. Migrate
   existing hashes to keyed HMAC; audit log stores a different,
   non-lookup identifier.
4. **Rate limit + lockout server-side.** Per-session and per-IP
   attempt counters in the DB (not client-supplied), progressive
   delay, generic failure messages on every auth path (the webhook
   already returns one generic 401; Aadhaar/app-ref paths still
   distinguish "not found" from "did not match").
5. **Webhook authentication end to end.** Confirm whether
   ElevenLabs signs personalisation webhooks (shared secret header)
   and whether Twilio signature applies to the actual call flow;
   then set `TWILIO_REQUIRE_SIGNATURE=true` and/or require the
   provider secret header. Phone-number lookup must not be an
   enumeration oracle for unauthenticated callers.
6. **Dashboard accounts.** Replace the shared password with real
   operator accounts/SSO and role-based access before real citizen
   analytics exist. Until then, `DASHBOARD_PASSWORD` must be set
   on the deployed dashboard.
7. **Deployment checklist.** Set `TRUSTED_CLIENT_SECRET` and
   `DASHBOARD_PASSWORD` in Render (now prompted by `render.yaml`),
   never set `SEVASARTHI_DEMO_MODE` on a deployed service, rotate
   secrets if ever shared, and re-test voice personalisation after
   enabling signature enforcement.

## Decisions needed from Praveen

- OTP provider / verified-identity source, and who pays for SMS.
- Whether KBA stays as fallback or is removed once OTP exists.
- Dashboard: shared password for now, or operator accounts.
- Confirm ElevenLabs/Twilio webhook signing behaviour on the real
  agent before `TWILIO_REQUIRE_SIGNATURE=true`.
