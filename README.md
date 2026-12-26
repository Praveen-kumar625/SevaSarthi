<div align="center">

# SevaSarthi

### Boliye, Seva Sunegi

**Government services, by voice, in the citizen's own language.**

Indian English first · Hindi second · No app · No form · Just speak

[![Python](https://img.shields.io/badge/Python-3.11%2B-1d3557?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-server-1d3557?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-agent-2d6a4f)](https://langchain-ai.github.io/langgraph/)
[![ElevenLabs](https://img.shields.io/badge/ElevenLabs-voice-b58900)](https://elevenlabs.io/)
[![Pinecone](https://img.shields.io/badge/Pinecone-RAG-5a4a7a)](https://www.pinecone.io/)
[![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-b58900?logo=streamlit&logoColor=white)](https://streamlit.io/)

[Why](#why-sevasarthi) · [Services](#what-a-citizen-can-do) ·
[Seva Yatra](#seva-yatra--the-architecture) · [One call](#one-call-step-by-step) ·
[Quickstart](#quickstart) · [Deploy](#deploy-on-render) · [Honest limits](#honest-limits)

</div>

> **Honest status.** SevaSarthi is a demo project. It is not connected to any
> real government system and it is not production-deployed. Every citizen in
> this repo is fictional seed data, made only to test the flow.

---

## Why SevaSarthi

For many citizens in India, government service still means a long form,
difficult English, and a far office. But almost every home has a phone,
and every citizen can speak.

SevaSarthi is built on one simple idea:

> **The service should listen to the citizen, in the citizen's own language.**

It speaks simple Indian English first and Hindi second. It uses respectful
words like "ji". It never asks for a full Aadhaar number. And when the citizen
is stuck, it prepares a human handoff — a real phone transfer happens only
when an operator number is configured (see Honest limits).

## What a citizen can do

| Need | The citizen simply says |
| --- | --- |
| Application status | "What is the status of my passport application?" |
| Book appointment | "Book an appointment for my driving licence." |
| List or cancel appointment | "Cancel my appointment for tomorrow." |
| Document request | "I need a copy of my birth certificate." |
| Document status | "Is my document ready?" |
| Common questions | "What documents are needed for a passport?" |
| Complaint | "I want to register a complaint." |
| Human help | "Please connect me to an officer." |

One call can hold many needs. Check status, book a follow-up, ask a question —
all in one conversation, in one language, without repeating anything.

---

## Seva Yatra — the architecture

SevaSarthi works like a journey with six stops.
The citizen does only the first stop: **speak**.
Every stop after that is the system's job.

```mermaid
flowchart LR
    A["1 · AWAAZ<br/>citizen speaks"] --> B["2 · VOICE<br/>ElevenLabs listens<br/>and replies"]
    B --> C["3 · SURAKSHA<br/>identity check<br/>by fixed rules"]
    C --> D["4 · SAMAJH<br/>LangGraph agent<br/>understands the need"]
    D --> E["5 · SEVA<br/>backend work<br/>and knowledge"]
    E --> F["6 · NAZAR<br/>dashboard<br/>watches quality"]
    F -.->|"quality review, manual"| B

    classDef gold fill:#fdf6e3,stroke:#b58900,color:#4a3410,stroke-width:2px
    classDef navy fill:#eef2f7,stroke:#1d3557,color:#1d3557,stroke-width:2px
    classDef sage fill:#e9f2ec,stroke:#2d6a4f,color:#14342b,stroke-width:2px
    class A,F gold
    class B,C navy
    class D,E sage
```

### Inside the journey

Read top to bottom. Each layer has one job, and hands over to the next.

```mermaid
flowchart TB
    subgraph L1["AWAAZ · the citizen"]
        CIT["Citizen on phone or browser<br/>Indian English first, Hindi second"]
    end

    subgraph L2["VOICE · ElevenLabs"]
        STT["Listens<br/>speech to text"]
        LANG["Finds the language<br/>switches voice"]
        FAQ0["Common questions<br/>answered from knowledge base<br/>no login needed"]
        TTS["Replies by voice<br/>respectful ji tone"]
        BACKUP["Backup model<br/>if our server is down,<br/>call still continues"]
    end

    subgraph L3["SURAKSHA · identity check, fixed rules"]
        AUTH["Last 4 digits of Aadhaar<br/>date of birth<br/>father name initial"]
        SAFE["Full Aadhaar never asked<br/>stored only as SHA-256 hash<br/>every attempt in audit trail"]
    end

    subgraph L4["SAMAJH · LangGraph agent"]
        PROXY["FastAPI Custom LLM proxy<br/>sentence-wise streaming<br/>circuit breaker and safe logging"]
        BRAIN["intent_classify routes by intent<br/>reads the conversation history sent"]
        NODES["9 service nodes<br/>status · appointment book, list, cancel<br/>document request, status · FAQ<br/>complaint · human handoff"]
        CHAIN["Rule-based next steps<br/>documents needed → list fetched itself<br/>rejected → appeal guidance itself"]
    end

    subgraph L5["SEVA AUR GYAAN · backend and knowledge"]
        API["Services backend<br/>FastAPI, mock government API"]
        DB[("Database<br/>SQLite demo, PostgreSQL ready")]
        RAG["RAG search<br/>guidance grounded in<br/>written rules when configured"]
        KB[("Knowledge base<br/>English and Hindi documents<br/>in Pinecone")]
    end

    subgraph L6["NAZAR · analytics"]
        DASH["Streamlit dashboard · 9 pages<br/>calls, intents, language, health, logs"]
    end

    CIT -->|"speaks"| STT --> LANG
    LANG -->|"common question"| FAQ0 --> TTS
    LANG -->|"personal work"| AUTH --> SAFE
    SAFE -->|"verified"| PROXY
    PROXY --> BRAIN --> NODES
    NODES --> CHAIN
    NODES --> API --> DB
    CHAIN --> RAG --> KB
    PROXY -.->|"server down"| BACKUP
    PROXY -->|"streamed answer"| TTS
    BACKUP --> TTS
    TTS -->|"speaks back"| CIT
    DB --> DASH

    classDef gold fill:#fdf6e3,stroke:#b58900,color:#4a3410,stroke-width:2px
    classDef navy fill:#eef2f7,stroke:#1d3557,color:#1d3557
    classDef sage fill:#e9f2ec,stroke:#2d6a4f,color:#14342b
    classDef plum fill:#f3eef8,stroke:#5a4a7a,color:#2e2445
    class CIT gold
    class STT,LANG,FAQ0,TTS,BACKUP navy
    class AUTH,SAFE gold
    class PROXY,BRAIN,NODES,CHAIN sage
    class API,DB,RAG,KB plum
    class DASH gold
```

**Three promises this design keeps:**

1. **Identity is decided by rules, not by the model.** The check is fixed and
   deterministic. The AI never guesses who is verified.
2. **Guidance answers are grounded in written service rules.** When the
   knowledge base is configured, RAG reads it in the citizen's language;
   below a relevance threshold the agent says it does not have the
   information instead of guessing.
3. **Failure degrades in steps.** Circuit breaker and a direct-model
   fallback exist in the backend; the voice platform backup model must be
   configured in the ElevenLabs dashboard — the deploy script does not
   set it.

### One call, step by step

```mermaid
sequenceDiagram
    actor Citizen
    participant Voice as ElevenLabs
    participant Auth as Identity check
    participant Agent as LangGraph agent
    participant API as Backend
    participant RAG as Knowledge base

    Citizen->>Voice: "Status of my passport application?"
    Voice->>Auth: Last 4 Aadhaar digits, birth date, father initial
    Auth-->>Voice: Verified
    Voice->>Agent: Conversation history
    Agent->>API: Get applications
    API-->>Agent: Status found
    alt Documents are needed
        Agent->>RAG: Which documents?
        RAG-->>Agent: List, in citizen language
    else Application rejected
        Agent->>RAG: Appeal guidance?
        RAG-->>Agent: Appeal steps
    end
    Agent-->>Voice: Clear answer, next step
    Voice-->>Citizen: Spoken reply, ji tone
```

Full design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) ·
Decisions: [docs/DECISIONS.md](docs/DECISIONS.md)

---

## How a call flows, in plain words

1. **Citizen calls** and speaks. Language is detected, reply comes in the
   same language.
2. **Common questions need no login.** General guidance is answered from
   the knowledge base when it is configured (Pinecone keys + indexed
   documents).
3. **Personal work needs identity.** Only last 4 Aadhaar digits, date of birth
   and father's name initial. Fixed rules decide, not the model.
4. **Agent understands.** LangGraph reads the conversation history sent with
   the request, finds the
   intent, and routes to the right service node — even if the topic changes.
5. **Work is done.** Status checked, appointment booked, complaint recorded.
   Needed next steps happen by rule, without the citizen asking twice.
6. **Fallback is safe.** If a part fails, the system steps down gracefully
   and can prepare a human handoff.

## Core components

| Part | What it does |
| --- | --- |
| **Voice layer** — ElevenLabs | Speech to text, text to speech, language detection, workflow auth gate, native knowledge base, backup model |
| **Agent brain** — LangGraph | 10 nodes: intent classification, then one of 9 service nodes (status, appointments, documents, FAQ, complaint, escalation); rule-based tool chaining; sentence-wise streaming |
| **Identity check** | Last 4 Aadhaar digits + birth date + father initial; SHA-256 hash; audit trail; personal data removed from logs |
| **Knowledge base** — RAG | English and Hindi service documents, chunked and embedded into Pinecone, searched with language and category filters |
| **Backend** — FastAPI | Mock government services: status, appointments with conflict checks, documents, catalogue; 23 fictional seed citizens |
| **Dashboard** — Streamlit | 9 pages: overview, intents, auth and language, knowledge gaps, flows, node details, health, AI insights, logs; rates show n/denominator; `DASHBOARD_PASSWORD` gate when set, visible warning when unset |
| **Phone entry** — Twilio | Optional personalisation webhook for inbound calls routed through ElevenLabs; a real number and voice setup are not part of this repo |
| **Citizen chat** — browser | Hindi/English chat with shortcuts, editable mic transcript, voice reply, retry; optional BYOK: the citizen's own provider key (OpenAI/Gemini/Claude/OpenRouter/DeepSeek/Groq, or an Azure/OpenAI-compatible/Ollama endpoint) stays in their browser, is sent only as request headers, and is never stored or logged on the server ([docs/BYOK.md](docs/BYOK.md)) |

### Graceful degradation

| Level | Condition | What the citizen feels |
| --- | --- | --- |
| 0 · Healthy | Normal | Full agent, every service |
| 1 · Degraded | Repeated agent failures | Circuit breaker opens, direct model answers, auto-retry after cooldown |
| 2 · Down | Our server unreachable | Voice platform backup model answers **only if configured in the ElevenLabs dashboard**; the deploy script does not set it |

## Tech stack

| Layer | Technology | Why |
| --- | --- | --- |
| Voice | ElevenLabs Conversational AI | Voice quality, workflow engine, Custom LLM support |
| Agent | LangGraph | Graph workflow, rule-based chaining |
| Model | OpenAI GPT-4o (GPT-4o-mini in the Level 1 fallback) | Reliable intent reading, English and Hindi |
| Server | FastAPI + SSE | Async, low-delay streaming |
| Vector store | Pinecone | Managed search, language and category filters |
| Embeddings | OpenAI text-embedding-3-small | Good for English and Hindi documents |
| Database | SQLite demo, PostgreSQL ready | SQLAlchemy models, easy to move |
| Dashboard | Streamlit + Plotly | Fast analytics and flow views |

---

## Quickstart

You need Python 3.11+. Chat needs an OpenAI key — the server
`OPENAI_API_KEY`, or a citizen's own key through BYOK in the browser.
ElevenLabs and Pinecone keys are needed only for the phone-voice agent
and knowledge-base answers.

```bash
git clone https://github.com/Praveen-kumar625/SevaSarthi.git
cd SevaSarthi

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # fill your own keys, never commit .env
```

Environment names, see [.env.example](.env.example):
`OPENAI_API_KEY` · `ELEVENLABS_API_KEY` · `ELEVENLABS_AGENT_ID` ·
`PINECONE_API_KEY` · `PINECONE_INDEX_NAME` · `PINECONE_ELEVENLABS_INDEX` ·
`DATABASE_URL` · `CUSTOM_LLM_URL` · `TWILIO_ACCOUNT_SID` ·
`TWILIO_AUTH_TOKEN` · `TWILIO_PHONE_NUMBER` · `LOG_LEVEL` · `DEFAULT_LANGUAGE` ·
`CITIZEN_FRONTEND_ORIGINS` · `TRUSTED_CLIENT_SECRET` · `TRUST_PROXY_HEADERS` ·
`SEVASARTHI_DEMO_MODE` · `TWILIO_REQUIRE_SIGNATURE` · `TWILIO_WEBHOOK_URL` ·
`DASHBOARD_PASSWORD`

Two of these decide whether personal data is reachable at all:
`TRUSTED_CLIENT_SECRET` authorises citizen-record endpoints (the agent
sends it server-side; browsers never see it) — without it those endpoints
fail closed, unless `SEVASARTHI_DEMO_MODE=true` is set for a local
fictional-data demo. `DASHBOARD_PASSWORD` gates the dashboard; unset, it
is open to anyone with the link and shows a warning. BYOK needs no
environment variable: the citizen's key lives in their browser only.

```bash
python -m api.seed_data                          # fictional citizen data
uvicorn agent.server:app --reload --port 8080    # backend + citizen page at /citizen
ngrok http 8080                                  # public URL for voice layer
python -m agent.deploy --dry-run                 # preview agent config
python -m agent.deploy                           # deploy agent to ElevenLabs
python -m streamlit run dashboard/app.py         # analytics dashboard
```

With `make`: `make install`, `make seed`, `make serve`, `make test`.
See the [Makefile](Makefile).

Citizen frontend v2 lives in [frontend-app/](frontend-app/) (Vite, React,
TypeScript, Tailwind): `cd frontend-app && npm install`, then
`VITE_DEV_BACKEND_URL=http://127.0.0.1:8080 npm run dev` so the dev proxy
reaches the backend started above (its default target is port 8000).
It talks to the same `POST /v1/chat/completions` endpoint; the static page
in `frontend/` stays as the same-origin fallback at `/citizen`. If the
frontend is hosted separately (for example Cloudflare Pages), set
`VITE_API_BASE_URL` to the backend URL at build time and add the frontend
origin to `CITIZEN_FRONTEND_ORIGINS` on the backend.

## Deploy on Render

This repo carries [render.yaml](render.yaml), a Render Blueprint with two
free services: **sevasarthi-backend** and **sevasarthi-dashboard**.
Seed data loads itself on backend start, and `/health` is the health check.

1. Render dashboard → **New → Blueprint** → select this repo.
2. Enter keys in the Render dashboard only. Never put keys in chat or code.
   An OpenAI key is required for server-key chat (citizens can also use
   BYOK). Set `TRUSTED_CLIENT_SECRET` on the backend or citizen-record
   endpoints fail closed, and `DASHBOARD_PASSWORD` on the dashboard or
   it is open to anyone with the link.
3. After first deploy, set `CUSTOM_LLM_URL` to
   `https://<backend-url>/v1/chat/completions` and use the same URL in the
   ElevenLabs agent Custom LLM setting.

Free-tier truth: services sleep, first request can take about 50 seconds,
both services share one PostgreSQL database, so backend conversation
logs can appear in the dashboard.

## Testing

```bash
python -m pytest tests/ -v
cd frontend-app && npm test && npm run build && npm run test:e2e
```

17 Python test files cover identity check, services, Aadhaar and date
parsing, handoff, logging privacy, BYOK, citation/PII guards and a golden
offline eval. Frontend unit tests (Vitest, `src/`) and Playwright E2E
(`e2e/`, mocked backend, mobile + desktop) are separate commands.
A manual voice roadmap is in
[tests/voice_e2e_test_roadmap.md](tests/voice_e2e_test_roadmap.md).

Honest note: live voice and live knowledge-base accuracy are not verified
by these suites; they need ElevenLabs, OpenAI and Pinecone keys and real
callers. What was run, and what was not: [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## Project structure

```
SevaSarthi/
├── agent/          LangGraph agent, 10 nodes, EN + HI prompts, server
├── api/            Mock government backend, auth, seed data
├── rag/            Knowledge pipeline: chunk, embed, retrieve
├── frontend/       Citizen chat + browser voice page (static fallback)
├── frontend-app/   Citizen frontend v2, Vite + React + TypeScript
├── dashboard/      Streamlit analytics, 9 pages
├── data/           Knowledge documents, English and Hindi
├── docs/           Architecture, decisions, flows, demo script, test results
├── tests/          Pytest suite, voice test roadmap
├── render.yaml     Render Blueprint, backend + dashboard
├── .env.example    Environment variable names
├── Makefile        install, seed, serve, test, deploy
└── requirements.txt
```

## Honest limits

- Not connected to any real government system or real citizen data.
- Not production-deployed. Backend and data are a simulation.
- Real phone-line voice quality, and numbers spoken aloud, still need
  live testing with real callers.
- No real human operator is connected by default; escalation prepares a
  handoff, and phone transfer needs explicit configuration.
- The ElevenLabs backup model is not set by the deploy script.
- Knowledge-base fees and working hours are not verified against
  official sources yet.
- BYOK covers browser chat only — not the voice path. Custom
  endpoints (Azure/OpenAI-compatible/Ollama) must be public https;
  a localhost endpoint on the citizen's own computer cannot be
  reached from the public server.

Demo flow, screenshot list and jury answers:
[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

Roadmap: verified tests, live Hindi and Indian English voice testing,
more Indian languages one at a time, and early human handoff when a caller
sounds angry or confused.

## Author

**Praveen Kumar Jayswal**

[Portfolio](https://praveen-kumar-jayswal.vercel.app) ·
[GitHub](https://github.com/Praveen-kumar625) ·
[LinkedIn](https://www.linkedin.com/in/praveen-kumar-jayswal-7b532226b)

---

<div align="center">

### Boliye, Seva Sunegi

*Every citizen deserves to be heard, in their own language.*

</div>
