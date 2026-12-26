# SevaSarthi Project Autopsy
Date: 26 December 2026. Local inspection only; no push or deploy in this stage.

## Reality
SevaSarthi is a citizen-services AI demo: LangGraph agent, FastAPI backend, shared PostgreSQL on Render, Streamlit analytics dashboard, Hindi/English knowledge files, and now a local citizen chat/voice page awaiting Praveen approval. Live backend and dashboard were verified earlier on 26 Dec 2026; this stage did not redeploy.

## Architecture
Citizen page (same-origin) -> POST /v1/chat/completions (SSE) -> LangGraph intent/service nodes -> API/DB/RAG where configured -> streamed reply -> optional browser speech. Dashboard reads shared PostgreSQL conversation logs. ElevenLabs can call the same Custom LLM endpoint when keys/agent are configured.

## Evidence table
| Area | Status | Evidence |
|---|---|---|
| Backend health/live | VERIFIED | Earlier live check 26 Dec: healthy, degradation 0 |
| Dashboard 9 pages/branding | VERIFIED | Earlier live check; dashboard/app.py |
| Shared PostgreSQL seed | VERIFIED | Render logs: 23 citizens, 26 applications, 6 offices, 5 appointments, 3 documents |
| Agent graph | PARTIALLY VERIFIED | 11 service/intent nodes in agent/graph.py; full journeys not retested live in this stage |
| Citizen chat page | IMPLEMENTED, LOCAL TESTING | frontend/index.html served at / and /citizen; not deployed |
| Browser voice | PARTIALLY VERIFIED | Web Speech API code with fallback; browser/device support varies, not claimed universal |
| ElevenLabs voice | BLOCKED | Keys/agent absent in Render |
| Pinecone RAG | BLOCKED | Pinecone key absent; local KB files exist |
| Knowledge accuracy | UNVERIFIED | KB exists in Hindi/English; official-source audit is Khushboo workstream, due 10 Jan |
| Auth | PARTIALLY VERIFIED | Demo auth endpoints exist; public page does not ask real Aadhaar/OTP |
| Tests | PARTIALLY VERIFIED | See TEST_RESULTS.md for real run outcomes |
| License | MISSING | No license decision yet |
| Public abuse guard | IMPLEMENTED, LOCAL | 20 chat requests/minute/IP, message/history limits, client maxlength |

## Team map
Vaishnavi: citizen chat experience, 5 Jan. MadhuLahari: Hindi/English voice, 5 Jan. Khushboo: knowledge correctness, 10 Jan. Gazal: adversarial QA, demo, presentation, 10/15 Jan. Praveen: integration, keys, deployment, release, final EY submission 17 Jan 2027 11:59 AM IST.

## Gaps and risks
No deployed citizen page yet; voice provider unproven; RAG key absent; knowledge sources not officially audited; free Render sleep; public endpoint can consume OpenAI quota; demo data is not real government data; no license; full E2E and mobile device testing pending.

## Priority graph
1. Praveen reviews citizen page locally. 2. Push/deploy only after approval. 3. Live chat smoke test Hindi/English. 4. Knowledge audit. 5. Adversarial QA. 6. Deck/demo. 7. EY submission.
