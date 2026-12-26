# SevaSarthi — Demo Script (Hindi / English)

Local demo and presentation guide. Every step below uses a feature
that exists in this repo today. Wording of AI replies will vary —
never promise the jury an exact sentence from the model.

**One-line opening (say this first, honestly):**

> "SevaSarthi is a demo. It is not connected to any real government
> system, and every citizen in it is fictional seed data. The idea:
> government service by voice, in the citizen's own language —
> Indian English first, Hindi second."
>
> "सेवासारथी एक डेमो है। यह किसी असली सरकारी सिस्टम से जुड़ा नहीं है,
> और इसमें हर नागरिक काल्पनिक seed data है। विचार यह है — सरकारी सेवा
> आवाज़ से, नागरिक की अपनी भाषा में।"

Never type or speak a real Aadhaar number, OTP, PIN, bank detail, or
a real API key on a shared screen during the demo.

---

## 1. Preflight (do this before anyone is watching)

Backend (terminal 1):

```bash
python -m api.seed_data                       # fictional citizens, safe to repeat
uvicorn agent.server:app --reload --port 8080
curl http://127.0.0.1:8080/health             # expect a healthy JSON reply
```

Citizen frontend (terminal 2). The Vite dev proxy defaults to port
8000, so point it at the backend you just started:

```bash
cd frontend-app
npm install
VITE_DEV_BACKEND_URL=http://127.0.0.1:8080 npm run dev   # http://localhost:5173
```

No-Node fallback: open `http://127.0.0.1:8080/citizen` — the static
page served by the backend itself, same chat endpoint.

Environment that decides what the demo can show (names only; values
stay in `.env` / the host dashboard, never on screen):

| Variable | Demo effect |
| --- | --- |
| `OPENAI_API_KEY` | Server key for chat. Without it (and without BYOK) chat replies fail; the page itself still loads. |
| `TRUSTED_CLIENT_SECRET` | Authorises citizen-record endpoints. Set it on the backend, or set `SEVASARTHI_DEMO_MODE=true` for a local fictional-data demo only — otherwise personal-record lookups fail closed with 403, by design. |
| `DASHBOARD_PASSWORD` | Dashboard login gate. If unset, the dashboard opens for anyone with the link and shows a warning saying so — set it before showing the dashboard publicly. |
| `PINECONE_API_KEY` + index names | Knowledge-base (RAG) answers. Without them, FAQ answers have no retrieved context; say so if asked. |
| `ELEVENLABS_API_KEY` / `ELEVENLABS_AGENT_ID` | Phone-voice agent only. The browser demo does not need them; browser mic/voice uses the Web Speech API. |

Warm-up: send one throwaway message before the audience arrives.
Free-tier hosts sleep; the first reply can take about 50 seconds.
Do not discover that live.

---

## 2. Five-minute demo flow

### Step 1 — The problem and the promise (30 seconds, no clicking)

> "For many citizens, government service still means a long form and
> difficult English. But every citizen can speak. SevaSarthi listens
> first — no app, no form."
>
> "बहुत से नागरिकों के लिए सरकारी सेवा का मतलब आज भी लंबा फॉर्म और कठिन
> अंग्रेज़ी है। लेकिन हर नागरिक बोल सकता है। सेवासारथी पहले सुनता है।"

Point at the demo warning on the page. Say it is deliberate: a demo
must never collect a real Aadhaar number or OTP.

### Step 2 — Common question, no login (1 minute)

Tap the **Common questions** shortcut, or type:

> "What documents are needed for a passport?"

Expected: a streamed reply in simple Indian English. If the
knowledge base is configured, the answer is grounded in the written
service documents; if it is not, the reply may be general or may
honestly say the information is not available — both are correct
behaviour to show, neither is a failure to hide.

### Step 3 — Switch to Hindi, conversation kept (1 minute)

Tap **हिन्दी**. The interface changes; the conversation stays.
Then tap **अर्जी की स्थिति** (Application status) or type:

> "मुझे अपनी अर्जी की स्थिति जाननी है।"

Expected: the assistant continues in Hindi and, for personal work,
asks for identity details — only the last 4 Aadhaar digits, date of
birth, and father's name initial. Say clearly:

> "Full Aadhaar is never asked. Identity is decided by fixed rules,
> not by the model guessing."
>
> "पूरा आधार कभी नहीं पूछा जाता। पहचान तय नियमों से होती है, मॉडल के
> अनुमान से नहीं।"

Use only fictional seed details if you complete this step; never a
real person's details. If `TRUSTED_CLIENT_SECRET` /
`SEVASARTHI_DEMO_MODE` are not set, personal lookups fail closed —
show that as the security design, not as a bug.

### Step 4 — Voice, both ways (1 minute)

Tap the microphone, speak one short question, and show that the
heard text lands in the box **editable** before sending:

> "मुझे अपॉइंटमेंट बुक करना है।"

Turn **Voice reply** on, send, and let the answer be read aloud.
Show **Stop voice** and the **Stop** button during a reply.

Honest note to say out loud: browser speech support varies
(best in Chrome/Edge); typing always works. This is browser voice,
not the ElevenLabs phone line.

### Step 5 — BYOK: your own key (45 seconds)

Open **Use your own API key (optional)**. Do **not** paste a real
key on a shared screen. Show the warning text and explain:

> "Like AURORA, a citizen can paste their own OpenAI key. It stays
> in this browser, is shown masked — last four only — travels only
> as a request header, and is never stored or logged on the server.
> Usage bills their account, so the page advises a limited key with
> a spending cap, and a clear button for shared devices. No key
> saved means the server key is used, and rate limits are the same
> either way."
>
> "नागरिक अपनी OpenAI key डाल सकता है। key इसी ब्राउज़र में रहती है,
> masked दिखती है, सर्वर पर सेव नहीं होती। खर्च उसी के खाते से कटता है।"

Detail and risks: [BYOK.md](BYOK.md).

### Step 6 — Dashboard, honest numbers (45 seconds)

Open the Streamlit dashboard (`python -m streamlit run
dashboard/app.py`). Show one page only — Overview or Auth &
Language — and point at the denominators:

> "Every rate shows its sample size, like 3 of 10. Zero data shows
> 'N/A (0/0)', never a fake 0 percent. This is demo data, and the
> dashboard says so on every page."

If `DASHBOARD_PASSWORD` is unset, the open-dashboard warning is
visible — name it before the jury finds it.

### Close (15 seconds)

> "Boliye, Seva Sunegi — every citizen deserves to be heard, in
> their own language. What you saw is a working demo on fictional
> data; the limits are written down, not hidden."
>
> "बोलिए, सेवा सुनेगी।"

---

## 3. Ten-minute version — extra stops, only if asked

- **Appointment / Documents / Complaint shortcuts** — same flow,
  Hindi or English. Complaint and appointment actions write to the
  mock backend database, not to any government system.
- **Human help** — say "Please connect me to an officer." The agent
  prepares a transfer message and summary. A real phone transfer
  happens only when `ENABLE_PHONE_TRANSFER=true` and
  `OPERATOR_TRANSFER_NUMBER` are configured; in this demo nobody
  real picks up. Say exactly that.
- **Failure behaviour** — turn Wi-Fi off and send: offline message.
  Send many messages fast: friendly rate-limit message with a
  **Try again** button. Stop a reply mid-stream: partial text stays.
- **New chat** — fresh conversation; language toggle alone never
  erases the conversation.
- **Architecture** — README "Seva Yatra" diagrams: voice layer,
  fixed-rule identity check, LangGraph agent (intent + 9 service
  nodes), mock backend + knowledge base, dashboard.
- **Tests** — `docs/TEST_RESULTS.md`: frontend unit tests, Playwright
  mobile + desktop with a mocked backend, axe checks, Python suite
  results and what was **not** run. Quote counts from that file
  only, on the day, after re-running.

---

## 4. Screenshot list

Already in the repo (local preview captures):

- [x] `docs/screenshots/citizen-mobile.png`
- [x] `docs/screenshots/citizen-desktop.png`

Capture before presenting (fictional data only, no keys visible,
mask anything personal). Suggested names in `docs/screenshots/`:

- [ ] `citizen-hindi-mobile.png` — Hindi UI after toggle, conversation kept
- [ ] `citizen-chat-reply.png` — one streamed answer, demo warning visible
- [ ] `citizen-byok-masked.png` — BYOK section open, masked `••••1234` form only, never a full key
- [ ] `citizen-voice-listening.png` — mic listening state with editable transcript
- [ ] `citizen-rate-limit-retry.png` — friendly limit message + Try again
- [ ] `dashboard-overview.png` — rates with n/denominator visible
- [ ] `dashboard-auth-language.png` — auth outcomes with sample size
- [ ] `architecture-seva-yatra.png` — README diagram rendered, for slides

Check each screenshot at full size before use: no real Aadhaar, OTP,
phone number, API key, or browser-profile detail in frame.

---

## 5. Honest limitations (say these before the jury asks)

- **Demo, not a government service.** Mock backend, 23 fictional
  seed citizens, no real citizen data, not production-deployed.
- **Knowledge answers need configuration.** RAG needs Pinecone +
  embedding keys and indexed documents; fee and working-hours facts
  in the knowledge base are not verified against official sources.
- **Voice has two separate paths.** Browser mic/TTS (this demo,
  support varies by browser) and the ElevenLabs phone agent
  (needs its own keys, agent setup, and a public backend URL).
  Real phone-line quality with real callers is not yet tested.
- **No real human on standby.** Escalation prepares a message and
  summary; actual transfer needs phone-transfer configuration.
- **Backup-model fallback is not configured by the deploy script.**
  Circuit-breaker degradation exists in the backend; the ElevenLabs
  backup LLM must be set in the ElevenLabs dashboard.
- **BYOK is browser-chat only, OpenAI only.** No user-chosen model
  or provider URL, by design. The key passes through the server for
  that one request; it is not stored or logged.
- **Identity check is demo-grade.** Last-4 + birth date + father
  initial with fixed rules and an audit trail — not a substitute
  for production OTP/ownership verification (design only, see
  [AUTH_DESIGN.md](AUTH_DESIGN.md)).
- **Free-tier hosting sleeps.** First request after idle can take
  about 50 seconds; the page has a 60-second timeout and retry.
- **Two languages.** Indian English and Hindi. More Indian
  languages are roadmap, not present tense.

## 6. Jury questions — short honest answers

- *"Is this live for citizens?"* — No. Demo on fictional data; the
  page and README say so.
- *"What if the model makes up a fee?"* — FAQ answers are grounded
  in retrieved documents with a relevance threshold and citation
  checks; below threshold it says it does not have the information.
  Fees in the documents are still unverified against official
  sources — that audit is pending, and we do not claim otherwise.
- *"Who pays for AI usage?"* — Server key by default; BYOK lets a
  citizen use their own OpenAI key, billed to them, same rate limit.
- *"Is my Aadhaar safe?"* — Full Aadhaar is never asked; the demo
  warning forbids sharing it. Stored identity data is hashed, logs
  are redacted, and personal-record endpoints fail closed without
  the trusted secret.
- *"Does it work without internet / on a basic phone?"* — The web
  demo needs internet. The phone path is designed for that, but it
  is not live-tested with real callers yet.
