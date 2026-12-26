# Conversation Flow Design

## State Diagram

```
                         ┌─────────────┐
                         │   GREETING   │
                         │  Greeting   │
                         └──────┬──────┘
                                │
                                ▼
                     ┌──────────────────┐
                     │ LANGUAGE DETECT   │
                     │ Language check      │
                     └────────┬─────────┘
                              │
                              ▼
                   ┌─────────────────────┐
                   │  INTENT DETECTION    │◄──────────────────┐
                   │  Need finding   │                   │
                   └────┬────┬────┬──┬──┬─┬──┬───┘           │
                        │    │    │  │  │ │  │                │
          ┌─────────────┘    │    │  │  │ │  └──────────┐    │
          │         ┌────────┘    │  │  │ └─────┐       │    │
          │         │       ┌─────┘  │  │       │       │    │
          ▼         ▼       ▼        │  ▼       ▼       ▼    │
     ┌────────┐┌────────┐┌───────┐   │┌──────┐┌──────┐┌────┐│
     │ STATUS ││APPOINT-││DOCU-  │   ││ FEE  ││COMP- ││OUT ││
     │ CHECK  ││ MENT   ││MENT   │   ││QUERY ││LAINT ││OF  ││
     │        ││BOOKING ││REQUEST│   ││      ││      ││SCOP││
     └───┬────┘└───┬────┘└──┬────┘   │└──┬───┘└──┬───┘└─┬──┘│
         │         │        │        │   │       │      │   │
         │         │        │        │   │       │      │   │
         ▼         ▼        ▼        │   ▼       ▼      │   │
    ┌─────────────────────────┐      │ ┌─────────────┐  │   │
    │    AUTH REQUIRED?       │      │ │ NO AUTH     │  │   │
    │  Identity check        │      │ │ NEEDED      │  │   │
    │  needed?               │      │ └──────┬──────┘  │   │
    └─────┬──────┬────────────┘      │        │         │   │
       YES│     NO│                  │        │         │   │
          ▼      │                   │        │         │   │
    ┌───────────┐│                   │        │         │   │
    │   AUTH    ││                   │        │         │   │
    │  FLOW    ││                    │        │         │   │
    └──┬────┬──┘│                    │        │         │   │
   OK  │  FAIL│  │                   │        │         │   │
       │     ▼  │                   │        │         │   │
       │┌──────┐│                   │        │         │   │
       ││HUMAN ││                   ▼        │         │   │
       ││TRANS-││            ┌───────────┐   │         │   │
       ││FER   ││            │  HUMAN    │   │         │   │
       │└──────┘│            │  TRANSFER │◄──┼─────────┘   │
       │        │            └───────────┘   │             │
       ▼        ▼                            ▼             │
    ┌──────────────────────────────────────────┐           │
    │           SERVICE DELIVERY               │           │
    │         Seva delivery                    │           │
    └─────────────────┬────────────────────────┘           │
                      │                                    │
                      ▼                                    │
               ┌──────────────┐                            │
               │   CLOSING     │                           │
               │   Closing     │                           │
               └──┬────────┬──┘                            │
                  │        │                               │
          "No" │        │ "Yes, one more thing"     │
                  ▼        └───────────────────────────────┘
           ┌───────────┐
           │    END     │
           │  Call      │
           │   ends     │
           └───────────┘
```

## Intent Routing Rules

| Intent | Auth Required | Tool Call | Fallback |
| -------- | :---: | --- | --- |
| Application status | Yes | `check_application_status` | Connect to officer |
| Appointment booking | Yes | `book_appointment` | Connect to officer |
| Document request | Yes | `request_document` | Connect to officer |
| General question | No | RAG retrieval | Say information not found and offer officer |
| Fee information | No | RAG retrieval | Say information not found and offer officer |
| Complaint or feedback | No | `file_complaint` | Connect to officer |
| Connect to officer | No | `transfer_to_human` | — |

## Authentication Flow

```
┌──────────────────────────────────────────────┐
│              AUTH FLOW                       │
│                                              │
│  1. privacy notice                      │
│     "This call may be recorded for quality and safety."         │
│                                              │                                     │
│                                              │
│  2. Collect fields ONE BY ONE                │
│     -                                        │
│     - Aadhaar: last four digits only       │
│     - DOB: valid date                        │
│                                              │
│  3. Verify against database                  │
│     ├─ SUCCESS → return citizen profile      │
│     └─ FAILURE → retry (max 3)               │
│         └─ 3 failures → human transfer       │
│                                              │
│  Security:                                   │
│  - Never ask or read back full Aadhaar     │
│  - Mask all PII in logs                      │
│  - Session auth expires after call ends      │
└──────────────────────────────────────────────┘
```

## Out-of-Scope Handling

### Strategy: 3-Step Graceful Decline
**Step 1 — Acknowledge and clarify:**
> "I understand. You want information about this topic."

**Step 2 — Explain limitation and redirect:**
> "Sorry, this is outside my service area. Please use the right department or channel for this topic."

**Step 3 — Offer escalation (if citizen insists):**
> "If you wish, I can connect you to an officer for more help."

### Common Out-of-Scope Categories

| Category | Example | Response |
| ---------- | --------- | ---------- |
| Legal advice | "Will I win my case?" | Suggest a lawyer |
| Medical | "Which hospital should I go to?" | Guide the citizen to the right public health channel. For emergency, say 112. |
| Political | "What do you think about a party?" | Decline politely and return to services |
| Other agencies | "Can I check my tax dues?" | Guide to the right department |
| Personal opinion | "Which school is best?" | Say clearly that SevaSarthi does not give personal opinions. |

## Language Management

### Architecture: Single Agent, Multiple Languages

```
┌─────────────────────────────────────────────────┐
│          Agent: Praveen (Multilingual)              │
│                                                  │
│  Primary Language: Indian English (en-IN)                  │
│  TTS Model: eleven_flash_v2_5 (multilingual)    │
│                                                  │
│  Language Presets:                                │
│  ┌─────────────────────────────────────────┐    │
│  │ EN: English                              │    │
│  │   - first_message: "Hello, welcome..."   │    │
│  │   - TTS: auto (flash v2 for EN)         │    │
│  └─────────────────────────────────────────┘    │
│                                                  │
│  System Tool: language_detection                 │
│  Triggers on:                                    │
│    1. User speaks different language than current │
│    2. User explicitly asks to switch language    │
└─────────────────────────────────────────────────┘
```

### Language Detection Flow

1. **Greeting** — Agent greets in primary language (Indian English)
2. **First user utterance** — Language detection tool analyzes audio
3. **Switch decision:**
   - User speaks Hindi → continue in Hindi
   - User speaks English → tool triggers, agent switches to English
   - User explicitly asks ("Can you speak English?") → tool triggers switch
4. **Ongoing** — Agent continues in detected language for rest of call

### Why Single Agent (Not Per-Language Agents)

| Approach | Pros | Cons |
|----------|------|------|
| **Single agent + presets** (chosen) | One endpoint, unified analytics, easy to add languages | First message always in primary language |
| **Separate agents per language** | Full control per language | Multiple endpoints, split analytics, double maintenance |

For a government service: one phone number, one agent, it just works. Adding Arabic later = one preset addition, not a new agent deployment.

### Known Behavior: Widget vs Production Language Switching

| Environment | STT Language Selection | Mid-Call Switch |
| ------------- | ---------------------- | ----------------- |
| **Widget / Test UI** | User selects language from dropdown before call starts. STT is locked to that language for the duration. Switching requires selecting a different language and starting a new call. | Not supported — widget limitation |
| **Telephony (Twilio/SIP)** | STT auto-detects language from audio. `language_detection` system tool triggers switch when user speaks a different language. | Supported — platform-native |

**Impact on testing:** When testing via dashboard widget, select Indian English or Hindi before starting the call. The `language_detection` system tool and our Custom LLM's language heuristics work correctly — but the widget's STT transcribes in the pre-selected language, so spoken Hindi gets transcribed wrongly if the wrong language is selected.

**Impact on production:** No impact. Telephony calls use audio-based language detection. The single-agent + language-presets architecture works as designed.

## Multi-Intent Handling

Citizens may have multiple needs in one call. Strategy:

1. **Detect first intent** — handle it completely
2. **At closing, ask** — "Is there anything else I can help you with?"
3. **If new intent** — loop back to intent detection (see diagram)
4. **Track completed intents** — don't re-ask for auth if already verified in this session

Example:

```
Citizen: "I want to check my application status, and I also need an appointment."
Agent:   (detects 2 intents, handles status check first)
         "First, let us check your application status. [completes status check]
          You also wanted an appointment. For which service?"
```
