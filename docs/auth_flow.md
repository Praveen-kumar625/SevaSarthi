# Caller Identity Verification Flow Design

**Author: Praveen Kumar Jayswal**

## Architecture: Workflow-Based Deterministic Authentication

Authentication is **not** left to LLM judgment. Following ElevenLabs' best practices for secure caller identity authentication, we use the platform's native **Workflows** system to enforce deterministic gating.

Reference: [Designing Secure Caller Identity Authentication Flows for Voice Agents](https://elevenlabs.io/blog/designing-secure-caller-identity-authentication-flows-for-voice-agents)

### Why Workflow-Based (Not Conversational)

| Approach | Risk | Our Choice |
|----------|------|:---:|
| LLM decides if user is authenticated | Prompt injection, hallucination, inconsistent gating | |
| **Dispatch tool + workflow edges** | Deterministic: tool returns boolean, workflow routes accordingly | **Yes** |

### Workflow Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    ElevenLabs Workflow                       │
│                                                             │
│  ┌─────────────────────┐                                    │
│  │  SUBAGENT 1          │                                   │
│  │  Greeting + Collect  │                                   │
│  │                      │                                   │
│  │  - Greet caller      │                                   │
│  │  - Detect language   │                                   │
│  │  - DPDP Act 2023 consent │                               │
│  │  - Identify intent   │                                   │
│  │  - Collect auth data │                                   │
│  │                      │                                   │
│  │  Tools: NONE         │                                   │
│  │  (no privileged      │                                   │
│  │   access)            │                                   │
│  └──────────┬───────────┘                                   │
│             │                                               │
│             │ LLM Condition: "User provided credentials"    │
│             ▼                                               │
│  ┌─────────────────────┐                                    │
│  │  DISPATCH TOOL       │                                   │
│  │  verify_identity     │                                   │
│  │                      │                                   │
│  │  Input:              │                                   │
│  │  - aadhaar          │                                   │
│  │  - date_of_birth     │                                   │
│  │  OR                  │                                   │
│  │  - app_ref_number    │                                   │
│  │  - last_name         │                                   │
│  │                      │                                   │
│  │  Output:             │                                   │
│  │  - is_error: bool    │                                   │
│  │  - citizen_profile   │                                   │
│  │  - error_message     │                                   │
│  └──────┬───────┬───────┘                                   │
│         │       │                                           │
│   SUCCESS│     FAILURE                                      │
│         │       │                                           │
│         ▼       ▼                                           │
│  ┌────────────┐ ┌─────────────────┐                        │
│  │ SUBAGENT 2 │ │ RETRY LOGIC     │                        │
│  │ Authenticated│ │                │                        │
│  │            │ │ attempt < 3:    │                        │
│  │ Tools:     │ │  → back to      │                        │
│  │ - status   │ │    Subagent 1   │                        │
│  │ - appoint. │ │                 │                        │
│  │ - document │ │ attempt >= 3:   │                        │
│  │ - complaint│ │  → human        │                        │
│  │ - RAG      │ │    transfer     │                        │
│  │            │ └────────┬────────┘                        │
│  │ Knowledge: │          │                                  │
│  │ - Full KB  │          ▼                                  │
│  │            │ ┌─────────────────┐                        │
│  └────────────┘ │ TRANSFER NODE   │                        │
│                 │ Human operator  │                        │
│                 └─────────────────┘                        │
└─────────────────────────────────────────────────────────────┘
```

### Key Design Decisions

1. **Subagent 1 has NO tools** — Cannot access citizen data, cannot perform actions. Only collects credentials.
2. **Dispatch tool is deterministic** — Returns `is_error: true/false`. Workflow routes based on this, not LLM opinion.
3. **Subagent 2 only reachable via success edge** — No prompt injection can bypass this gate.
4. **Retry counter tracked via dynamic variable** — `auth_attempt_count` incremented on each failure, expression edge checks `auth_attempt_count >= 3`.

## Authentication Methods

### Method A: Aadhaar + Date of Birth (Primary)

| Field | Format | Validation |
|-------|--------|------------|
| Aadhaar No | 12 digits | 12-digit format check + DB lookup |
| Date of Birth | DD/MM/YYYY or spoken ("15 March 1990") | Valid date + matches DB record |

**Aadhaar format validation:**
- Aadhaar is a 12-digit number issued by UIDAI
- There is **no checksum digit** — validate the 12-digit format only
- This is validated **before** hitting the database — rejects obviously invalid numbers instantly

### Method B: Application Reference Number + Last Name (Secondary)

| Field | Format | Validation |
|-------|--------|------------|
| Application Ref | Format: `YYYY-IN-NNNN` | Regex format check + DB lookup |
| Last Name | Text | Case-insensitive match against DB |

### Collection Strategy

Fields are collected **one by one**, not all at once:

```
Agent: "मुझे आपकी पहचान सत्यापित करनी है। अपना आधार नंबर बताइए?"
User:  "123456789012"
Agent: "धन्यवाद। आपकी जन्म तिथि भी बताइए?"
User:  "15 March 1990"
Agent: (verify_identity tool call happens here)
```

**Why one by one:**
- Voice input is error-prone — collecting all at once leads to misheard digits
- Agent can validate format after each field and ask for correction immediately
- Better UX — feels like a natural conversation, not a form

## DPDP Act 2023 Compliance

### Consent Notice (Before Data Collection)

```
Hindi:
"यह कॉल गुणवत्ता और सुरक्षा उद्देश्यों के लिए रिकॉर्ड किया जा रहा है।
 आपका व्यक्तिगत डेटा डीपीडीपी अधिनियम 2023 के तहत संसाधित किया जा रहा है।
 जारी रखने से, आप अपने व्यक्तिगत डेटा के प्रसंस्करण पर सहमति देते हैं।"

English:
"This call is recorded for quality and security purposes.
 Your personal data is processed in accordance with the Digital Personal
 Data Protection Act 2023 (India). By continuing, you consent
 to the processing of your personal data."
```

**When:** Delivered once, at the start of authentication flow (Subagent 1), before any personal data is collected.

### Data Handling Rules

| Data | Logged | Stored | Retention |
|------|:------:|:------:|-----------|
| Aadhaar | Masked (1234****9012) | Hashed (SHA-256) | 30 days |
| Date of Birth | Masked (**/**/1990) | Hashed | 30 days |
| Application Ref | Masked (2024-IN-****) | Plain | 30 days |
| Last Name | First letter only (S***) | Hashed | 30 days |
| Auth result (pass/fail) | Full | Full | 90 days |
| Conversation transcript | PII-redacted | PII-redacted | 90 days |

### Audit Trail

Every auth attempt generates an audit record:

```json
{
  "timestamp": "2026-04-02T18:30:00Z",
  "session_id": "conv_abc123",
  "event": "auth_attempt",
  "method": "aadhaar_dob",
  "attempt_number": 1,
  "result": "success",
  "citizen_id_hash": "sha256:a1b2c3...",
  "ip_or_caller_id": "redacted"
}
```

No PII in audit records — only hashed identifiers.

## Security Boundaries

### What Agent CAN Say

- First name after authentication: "Namaste, Rajesh ji."
- Last four digits of Aadhaar for confirmation only. Never read the full number back.
- Application status, appointment details, general info

### What Agent CANNOT Say

- Full Aadhaar number — never ask for it and never repeat it back
- Full date of birth — NEVER repeat back
- Other citizens' data — even if asked
- Application outcome guarantees — "approved" vs "under review"
- Legal advice about rejected applications

### What Agent CANNOT Do

- Proceed to privileged tools without successful auth (enforced by workflow, not prompt)
- Store raw Aadhaar in any log. The PII redaction filter must block it.
- Skip privacy notice
- Allow more than 3 auth attempts

## Retry and Failure Handling

```
Attempt 1 (fail):
  "The details did not match. Please try again.
   Please tell me only the last four digits of your Aadhaar."

Attempt 2 (fail):
  "The details still did not match. You have one more try.
   We can also verify with your application reference."

Attempt 3 (fail):
  "Sorry, I could not verify your identity. For your safety,
   I am connecting you to an officer. Please wait."
  → Transfer to human operator
```

### Progressive Guidance

Each retry gives more specific help:
1. First failure: Simple "try again"
2. Second failure: Offer the application reference method
3. Third failure: Automatic human transfer — no more retries

## Voice-Specific Edge Cases

| Edge Case | Handling |
|-----------|----------|
| Numbers misheard | Agent confirms only the last four digits |
| Caller says Aadhaar digits with spaces | Remove spaces and validate the last four digits |
| Caller gives the full Aadhaar number | Stop them politely and ask only for the last four digits |
| Caller gives DOB in wrong format | Agent asks for the full date of birth in simple words |
| Caller refuses to give Aadhaar digits | Offer Method B (Application Ref + Last Name) |
| Caller asks why auth is needed | Explain in simple Indian English or Hindi why identity check is needed |
