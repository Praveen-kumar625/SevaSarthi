<div align="center">

# SevaSarthi

### Boliye, Seva Sunegi

**India citizen services voice agent — Indian English first, Hindi second.**

A citizen calls, speaks in simple words, and gets help with government services:
application status, appointments, document requests, complaints and common questions.
No app to install. No form to fill. Just voice.

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-agent-1C3C3C)](https://langchain-ai.github.io/langgraph/)
[![ElevenLabs](https://img.shields.io/badge/ElevenLabs-voice-black)](https://elevenlabs.io/)
[![Pinecone](https://img.shields.io/badge/Pinecone-RAG-000000)](https://www.pinecone.io/)
[![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)

</div>

> **Honest status:** This is a demo project. It is not production-deployed and it is
> not connected to any real government system. All citizen data in this repo is
> fictional seed data, made only for testing the flow.

---

## Why SevaSarthi

Many citizens in India still find government services hard to use. Forms are long,
websites are in difficult English, and offices are far. But almost every home has
a phone, and every citizen can speak.

SevaSarthi is built on one simple idea: **the service should listen to the citizen,
in the citizen's own language.** It speaks simple Indian English first and Hindi
second, uses respectful words like "ji", and never asks for a full Aadhaar number.

## What it can do

| Service | What the citizen can say |
| --- | --- |
| Application status | "What is the status of my passport application?" |
| Book appointment | "Book an appointment for my driving licence." |
| List / cancel appointment | "Cancel my appointment for tomorrow." |
| Document request | "I need a copy of my birth certificate." |
| Document status | "Is my document ready?" |
| Common questions | "What documents are needed for a passport?" |
| Complaint | "I want to register a complaint." |
| Human help | "Please connect me to an officer." |

One call can cover more than one need. A citizen can check status, book a
follow-up appointment and ask a question in the same conversation.

## How a call flows

1. **Citizen calls** and speaks in Indian English or Hindi. The voice layer
   detects the language and replies in the same language.
2. **Common questions first.** Before login, general questions are answered from
   the knowledge base. No personal data is needed for this.
3. **Identity check.** For personal work, the citizen gives only the last 4 digits
   of Aadhaar, date of birth and father's name initial. This check is fixed and
   rule-based. The AI model does not decide who is verified.
4. **Agent understands the need.** A LangGraph agent reads the full conversation,
   finds the intent and routes it to the right service node.
5. **Work gets done.** The agent calls the backend, checks status, books the
   appointment or records the complaint, and speaks the result clearly.
6. **Safe fallback.** If one part fails, the system degrades in steps instead of
   cutting the call. The citizen always gets some help, or a human handoff.

## Architecture — Seva Yatra, awaaz se seva tak

SevaSarthi is built like a journey with six stops. The citizen only speaks.
Every stop after that is the system's job, not the citizen's.

```mermaid
flowchart TB
    subgraph Y1["1 · AWAAZ — the citizen speaks"]
        CIT["Citizen<br/>phone or browser widget"]
        LANG["Indian English first<br/>Hindi second"]
        CIT --- LANG
    end

    subgraph Y2["2 · VOICE LAYER — ElevenLabs"]
        STT["Speech to text"]
        LD["Language detection<br/>and voice switching"]
        WF["Workflow engine<br/>fixed routing, not model guess"]
        NKB["Native knowledge base<br/>common questions, no login needed"]
        TTS["Text to speech<br/>respectful ji tone"]
        BKP["Backup model fallback<br/>if our server is down"]
    end

    subgraph Y3["3 · SURAKSHA — identity check, rule-based"]
        AUTH["Dispatch tool<br/>POST /auth/verify/webhook"]
        CRED["Last 4 digits of Aadhaar<br/>plus date of birth<br/>plus father name initial"]
        HASH["Aadhaar stored as SHA-256 hash<br/>never the full number"]
        AUDIT["Audit trail<br/>every attempt recorded"]
        RETRY["Auth retry<br/>simple guidance, no dead end"]
    end

    subgraph Y4["4 · SAMAJH — LangGraph agent brain"]
        PROXY["FastAPI Custom LLM proxy<br/>POST /v1/chat/completions"]
        SSE["Sentence-wise SSE streaming<br/>natural speech, low delay"]
        CB["Circuit breaker<br/>3 failures, 60 second cooldown<br/>then direct model fallback"]
        PII["PII-redacted logging<br/>personal data removed"]
        IC["intent_classify<br/>reads full conversation"]
        SR["service_router<br/>right node, even if topic changes"]
        subgraph NODES["9 service nodes"]
            SC["status_check"]
            AB["appointment_book"]
            AL["appointment_list"]
            AC["appointment_cancel"]
            DR["document_request"]
            DS["document_status"]
            FAQ["faq_answer"]
            CMP["complaint"]
            ESC["escalate<br/>human handoff"]
        end
        CHAIN["Deterministic tool chaining<br/>more documents needed means<br/>document list is fetched itself<br/>rejected means appeal guidance itself"]
    end

    subgraph Y5["5 · SEVA AUR GYAAN — backend and knowledge"]
        API["Mock government backend<br/>FastAPI services API"]
        DB[("SQLite demo<br/>PostgreSQL ready<br/>citizens, applications,<br/>appointments, documents, logs")]
        RAG["RAG retriever<br/>language and category filters"]
        PIN[("Pinecone vector store<br/>English and Hindi<br/>knowledge documents")]
        KB["Knowledge base files<br/>passport, ID card, driving licence,<br/>civil registry, general"]
        EMB["Chunk, embed, upsert<br/>OpenAI embeddings"]
        TW["Twilio webhook<br/>optional phone entry"]
    end

    subgraph Y6["6 · NAZAR — analytics dashboard"]
        DASH["Streamlit dashboard<br/>9 pages"]
        PAGES["Overview · Intents and Performance<br/>Auth and Language · Knowledge Gaps<br/>Conversation Flows · Node Details<br/>System Health · AI Insights · Logs"]
        DASH --- PAGES
    end

    CIT -->|"speaks"| STT
    STT --> LD --> WF
    WF -->|"common question"| NKB
    NKB -->|"answer without login"| TTS
    WF -->|"personal work"| CRED --> AUTH
    AUTH --> HASH
    AUTH --> AUDIT
    AUTH -->|"not verified"| RETRY --> WF
    AUTH -->|"verified"| PROXY
    PROXY --> CB
    CB -->|"healthy"| IC --> SR
    CB -->|"degraded"| BKP
    BKP --> TTS
    SR --> SC & AB & AL & AC & DR & DS & FAQ & CMP & ESC
    SC --> CHAIN
    CHAIN --> RAG
    FAQ --> RAG
    RAG --> PIN
    KB --> EMB --> PIN
    SC & AB & AL & AC & DR & DS --> API
    CMP --> API
    ESC -->|"handoff record"| DB
    API --> DB
    PROXY --> PII --> DB
    PROXY --> SSE --> TTS
    TTS -->|"speaks back"| CIT
    TW -.->|"optional"| WF
    DB --> DASH

    classDef citizen fill:#fdf6e3,stroke:#b58900,color:#073642,stroke-width:2px
    classDef voice fill:#eef2f7,stroke:#1d3557,color:#1d3557
    classDef safe fill:#f7ead7,stroke:#9a6b1f,color:#4a3410
    classDef brain fill:#e9f2ec,stroke:#2d6a4f,color:#14342b
    classDef data fill:#f3eef8,stroke:#5a4a7a,color:#2e2445
    classDef nazar fill:#fdf6e3,stroke:#b58900,color:#073642
    class CIT,LANG citizen
    class STT,LD,WF,NKB,TTS,BKP voice
    class AUTH,CRED,HASH,AUDIT,RETRY safe
    class PROXY,SSE,CB,PII,IC,SR,SC,AB,AL,AC,DR,DS,FAQ,CMP,ESC,CHAIN brain
    class API,DB,RAG,PIN,KB,EMB,TW data
    class DASH,PAGES nazar
```

### One call, step by step

```mermaid
sequenceDiagram
    actor Citizen
    participant Voice as ElevenLabs voice layer
    participant Auth as Identity check
    participant Proxy as FastAPI Custom LLM proxy
    participant Agent as LangGraph agent
    participant API as Services backend
    participant RAG as Pinecone RAG
    participant DB as Database and logs

    Citizen->>Voice: "What is the status of my passport application?"
    Voice->>Voice: Speech to text, language detected
    Voice->>Auth: Last 4 Aadhaar digits, date of birth, father initial
    Auth->>DB: Check hashed record, write audit entry
    DB-->>Auth: Verified citizen
    Auth-->>Voice: Verified, personal services open
    Voice->>Proxy: Full conversation history
    Proxy->>Agent: intent_classify, then service_router
    Agent->>API: Get citizen applications
    API->>DB: Read application status
    DB-->>API: Status found
    alt More documents are needed
        Agent->>RAG: Fetch required document list itself
        RAG-->>Agent: Documents in citizen language
    else Application is rejected
        Agent->>RAG: Fetch appeal guidance itself
        RAG-->>Agent: Appeal steps in citizen language
    end
    Agent-->>Proxy: Clear answer with next step
    Proxy->>DB: Log intent, timing, node, tool chain
    Proxy-->>Voice: Sentence-wise SSE stream
    Voice-->>Citizen: Spoken answer, respectful ji tone
```

Detailed design with sequence diagrams: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
Key decisions and trade-offs: [docs/DECISIONS.md](docs/DECISIONS.md)

## Core components

### 1. Voice layer — ElevenLabs

Speech-to-text, text-to-speech, language detection and voice switching.
One agent serves both languages: Indian English is primary, Hindi is the preset.
The workflow engine keeps the identity check deterministic, outside the model.

### 2. Agent brain — LangGraph

An 11-node graph manages the conversation after identity check:
`intent_classify`, `service_router`, `status_check`, `appointment_book`,
`appointment_list`, `appointment_cancel`, `document_request`, `document_status`,
`faq_answer`, `complaint` and `escalate`.

Some steps are chained by rule, not left to chance. If a status says more
documents are needed, the agent itself looks up which documents. If an
application is rejected, it gives appeal guidance. Replies stream sentence by
sentence, so speech sounds natural.

### 3. Safe identity check

- Only the **last 4 digits** of Aadhaar, never the full number
- Date of birth and father's name initial
- Aadhaar stored as a SHA-256 hash, personal data removed from logs
- Every verification attempt is written to an audit trail

### 4. Knowledge base — RAG

40 documents in English and Hindi across passport, ID card, driving licence,
civil registry and general topics. Documents are chunked, embedded and stored in
Pinecone, so answers come from written service rules, not from model memory.

### 5. Mock government backend — FastAPI

A full simulation of a government backend: application status, appointments with
conflict checks, document requests and a service catalogue. Seed data has
23 fictional citizens with Indian names and applications in different states.

### 6. Analytics dashboard — Streamlit

A 9-page dashboard shows call volume, intents, response time, identity-check
success, language use, knowledge gaps, conversation flows, system health and
logs. It helps find where citizens get stuck.

### 7. Graceful degradation

| Level | Condition | Behaviour |
| --- | --- | --- |
| 0 — Healthy | Normal operation | Full LangGraph agent with all nodes |
| 1 — Degraded | Repeated agent failures | Circuit breaker opens, direct model call, auto-retry after cooldown |
| 2 — Down | Custom server unreachable | Voice platform falls back to its native model |

## Tech stack

| Part | Technology | Why |
| --- | --- | --- |
| Voice | ElevenLabs Conversational AI | Voice quality, workflow engine, custom LLM support |
| Agent | LangGraph | Graph workflow with rule-based tool chaining |
| Model | OpenAI GPT-4o | Reliable intent reading in English and Hindi |
| Server | FastAPI + SSE | Async streaming with low delay |
| Vector store | Pinecone | Managed search with language and category filters |
| Embeddings | OpenAI text-embedding-3-small | Good quality for English and Hindi documents |
| Database | SQLite (demo), PostgreSQL ready | SQLAlchemy models, easy to move |
| Dashboard | Streamlit + Plotly | Fast analytics pages and flow diagrams |

## Quickstart

You need Python 3.11+, and API keys for ElevenLabs, OpenAI and Pinecone.

```bash
git clone https://github.com/Praveen-kumar625/SevaSarthi.git
cd SevaSarthi

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # then fill in your own keys
```

Environment variables (names only, see [.env.example](.env.example)):

`ELEVENLABS_API_KEY`, `ELEVENLABS_AGENT_ID`, `OPENAI_API_KEY`,
`PINECONE_API_KEY`, `PINECONE_INDEX_NAME`, `PINECONE_ELEVENLABS_INDEX`,
`DATABASE_URL`, `CUSTOM_LLM_URL`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`,
`TWILIO_PHONE_NUMBER`, `LOG_LEVEL`, `DEFAULT_LANGUAGE`

Run it:

```bash
python -m api.seed_data                          # seed fictional citizen data
uvicorn agent.server:app --reload --port 8080    # start the server
ngrok http 8080                                  # public URL for the voice layer
python -m agent.deploy --dry-run                 # preview agent config
python -m agent.deploy                           # deploy agent to ElevenLabs
python -m streamlit run dashboard/app.py         # analytics dashboard
```

On Windows with `make`, the same steps are `make install`, `make seed`,
`make serve` and `make test`. See the [Makefile](Makefile).

## Testing

```bash
python -m pytest tests/ -v
```

The repo has 11 test files covering identity check, services, Aadhaar and date
parsing, handoff, logging privacy and language detection, plus a manual voice
test roadmap in [tests/voice_e2e_test_roadmap.md](tests/voice_e2e_test_roadmap.md).

Honest note: after this project was restored, the full test suite has not been
re-verified end to end, and live voice tests need ElevenLabs and OpenAI keys.
See [docs/test_report.md](docs/test_report.md) for the current state.

## Project structure

```
SevaSarthi/
├── agent/          # LangGraph agent: graph, 11 nodes, prompts (EN + HI), tools, server
├── api/            # Mock government backend: auth, services, models, seed data
├── rag/            # Knowledge base pipeline: chunk, embed, retrieve
├── dashboard/      # Streamlit analytics dashboard (9 pages)
├── data/           # Knowledge base documents in English and Hindi
├── docs/           # Architecture, decisions, auth flow, conversation flow, test report
├── tests/          # Pytest suite and voice test roadmap
├── .env.example    # Environment variable names
├── Makefile        # install, seed, serve, test, deploy
└── requirements.txt
```

## Limits and roadmap

What this project is not, said clearly:

- Not connected to any real government system or real citizen data
- Not production-deployed; the backend and data are a simulation
- Voice quality on real phone lines, and numbers spoken aloud, still need
  live testing with real callers

Planned next steps:

- Re-run and fix the full test suite, then publish the verified report
- Live voice testing with Indian English and Hindi speakers
- More Indian languages, one at a time, with the same respectful tone
- Sentiment tracking so angry or confused callers reach a human sooner

## Author

**Praveen Kumar Jayswal**

[Portfolio](https://praveen-kumar-jayswal.vercel.app) ·
[GitHub](https://github.com/Praveen-kumar625) ·
[LinkedIn](https://www.linkedin.com/in/praveen-kumar-jayswal-7b532226b)

---

<div align="center">

*SevaSarthi — because every citizen deserves to be heard, in their own language.*

</div>
