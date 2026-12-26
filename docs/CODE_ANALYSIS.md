# SevaSarthi Code Analysis — every line, every word

Date: 26 December 2026. Praveen's instruction: analyse every line of the whole repo before writing code; every word in the repo matters; no careless deletion, rename or rewording. Any wording change after this analysis must be deliberate, justified here or in DECISION_LOG, and preserve meaning.

Coverage: agent/ 29 files, api/+dashboard/+rag/ 15 source files (3,302 lines), tests/ all files, data/knowledge_base 40 Markdown + manifest, docs/ all, frontend/index.html, frontend-app/src + configs. node_modules/dist/lockfile internals inventoried, not line-read. __pycache__ excluded.

## Top findings that drive the loop

1. Nodes hardcode http://localhost:8080 while production serves API routers in the same process on Render $PORT — service calls fail in prod and failures are swallowed as empty results.
2. Public chat trust defect already fixed cycle 2 (system/auth/profile stripping).
3. Complaint node promises recorded complaint + reference with zero persistence; escalate summary never sent; handoff transfer is fictional queue position.
4. Hindi slot selection can never trigger: detection requires literal 'option'.
5. Turkish-era remnants in prompts/tests/fixtures (examples, lira, +90 number, Turkish assertion fallbacks) mask India-first regressions.
6. Knowledge-base fees/procedures carry no official sources; some claims look invented; must not be quoted as verified until Khushboo audit.
7. service_router LLM reply generated then discarded; workflow-node routing dead; import-time ChatOpenAI crashes without key.
8. Tests: substring-or assertions, some vacuous/contradictory; green does not prove correct/safe.

## Deliberate wording/code changes after analysis (justified)

- API base: env GOV_API_BASE_URL, else http://127.0.0.1:$PORT (default 8080 locally) — preserves local behaviour, fixes prod same-process calls.
- Turkish prompt examples replaced with Hindi/Indian-English equivalents of same meaning; transfer number from env OPERATOR_TRANSFER_NUMBER, empty default, transfer only when configured — removes foreign number, no fake transfer.
- Complaint message: honest demo wording, no invented reference number or supervisor timeline.
- Hindi slot detection accepts Hindi offer wording as well as English.


---

# Part: Agent

# `agent/` — line-by-line analysis

Scope: every non-binary file under `agent/` (29 files: 26 Python, 2 prompt Markdown, counting 4 empty `__init__.py`). `__pycache__/*.pyc` excluded as build artifacts. Read-only analysis; line refs are `file:line` at time of reading. Cross-references outside `agent/` (e.g. `render.yaml`, `api/`, `rag/`) are noted only where they change the meaning of `agent/` code.

## How it fits together

ElevenLabs (voice) or the public citizen page POSTs OpenAI-style messages to `agent/server.py` (`/v1/chat/completions`). Server extracts language/auth/workflow-node, builds partial `AgentState`, runs the LangGraph graph (`agent/graph.py`): `START → intent_classify → service_router → (route_by_intent) → one service node → END`, then streams only the **last** message back as SSE sentence chunks. Service nodes are mostly deterministic: keyword detection + sync `httpx` calls to a government API + hardcoded en/hi reply strings. LLM use: intent classification, `service_router`, FAQ (RAG+LLM), escalate (2 calls), plus Level-1 fallback in server. `agent/deploy.py` pushes prompt/tools/voice config to ElevenLabs; it does not deploy this server.

## Cross-cutting findings (highest impact first)

1. **Government API address hardcoded to `http://localhost:8080` in 7 nodes** (`status_check.py:27`, `appointment_book.py:24`, `appointment_cancel.py:17`, `appointment_list.py:16`, `document_request.py:18`, `document_status.py:16`, `escalate.py:29`), no env override. But `server.py:163-175` mounts the API routers in the same process, and production starts uvicorn on Render's `$PORT` (`render.yaml:36`), not 8080. So in production every node API call fails unless something else listens on 8080. Failures are swallowed as empty/`None` (see #6), so symptoms are silent wrong answers ("no appointments", profile-fallback status), not errors. Locally it only works because the Makefile/README run port 8080.
2. **`service_router` LLM reply is generated then discarded.** Graph always runs `intent_classify → service_router → service node` (`graph.py:125-126`); `service_router.py:41-48` appends an LLM message, the service node appends another, and `server.py:515-519` streams only `final_messages[-1]`. Every turn pays an extra GPT-4o call (latency + cost + a failure point) whose text the citizen never hears. Its docstring model ("workflow edges route") does not match the actual graph.
3. **Workflow-node routing is dead.** `entry_router` (`graph.py:50-72`) checks `workflow_node` then unconditionally `return "intent_classify"` (the `if` body is `pass`, L68-71). Server still parses `[NODE:xxx]` (`server.py:407-412`) and passes it in, but it only reaches analytics (`server.py:565`). Docstrings at `graph.py:5-8,51-65` and `state.py:68` describe routing that does not happen.
4. **Import-time side effects can crash startup.** Module-level `ChatOpenAI(...)` in `intent_classify.py:49`, `service_router.py:20`, `faq_answer.py:21`, `escalate.py:33` — `langchain_openai` raises at construction if `OPENAI_API_KEY` is unset, so importing `agent.graph`/`agent.server` fails before any health endpoint exists. `get_logger()` (called at import in almost every module) opens `FileHandler("data/agent.log")` relative to CWD (`logging_config.py:73`) — crashes if `data/` doesn't exist relative to wherever the process was launched, and writes logs to a different place per launch directory. `load_dotenv()` runs at import in `config.py:14`, `graph.py:17`, `server.py:23`. `graph.py:138` compiles a graph at import; `server.py:38` compiles another.
5. **Auth is "profile present", not verified status.** No node reads `auth_status` (grep: only `state.py:61` declares it, server sets it); nodes gate on `if not profile` only. Server sets `auth_status="authenticated"` from a lone `Citizen name:` regex match in the system prompt (`server.py:415,420-421`) — no ID/ref required — producing a profile with `citizen_id=None`. That profile then flows into nodes that POST `citizen_id: None` (`document_request.py:121`, `appointment_book.py:240`) or report "no records" (`appointment_list.py:50-55`, `document_status.py:50-55`) instead of asking to verify. Mitigating factor: system messages are stripped for untrusted callers (`server.py:370-374`), so this path needs the trusted secret; the risk is a trusted template containing `Citizen name:` with a placeholder/unverified value.
6. **API failure ≡ empty result.** Every `_fetch_*` returns `[]`/`None` on non-200 and on `RequestError` (e.g. `status_check.py:68-91`, `appointment_list.py:19-28`). Nodes then tell the citizen they have no appointments/documents/requests, or (status) silently fall back to stale profile data (`status_check.py:283-295`). No node distinguishes "API down" from "genuinely none", and `api_calls_count` analytics still count the failed call. Combined with #1, production behaviour is confidently wrong rather than degraded.
7. **Direct dict indexing on API payloads = crash on shape drift.** `app["status"]`/`app["service_type"]` (`status_check.py:246-250,264-265`), `slot['date'/'time'/'office']` (`appointment_book.py:144,277,282`), `a['id'/'appointment_date'/...]` (`appointment_cancel.py:112,117,136-137`), `a['service_type'/'office'/'status']` (`appointment_list.py:60-70`), `d['document_type'/'request_ref'/'status'/'estimated_days']` (`document_status.py:59-72`). A missing/renamed field raises `KeyError`, fails the whole graph turn, and increments the circuit breaker. Only `status_check._build_detail_message` uses `.get` consistently (L96-102).
8. **Turkish remnants from the pre-India codebase** (user-visible via prompts/examples): `faq_answer.py:30-33` (TTS number examples "sekiz/bes bin/sabah sekiz/5.750 TL/lira"), `:48` ("sen robot musun?"), `:50` ("ne yapabilirsin?"), `:60-61` `NO_RESULTS_TR` (dead, see file note); `intent_classify.py:28-31` ("sonu 901 ile bitiyor", "sen robot musun?", "ne yapabilirsin?"); `escalate.py:43` (Turkish example sentence), `:96-97` (frustration words `kizgin/sinirli/sacma/rezalet/berbat`, no Hindi equivalents), `:30` transfer number `+905001234567` (Turkey country code); `aadhaar.py:17` docstring ("sonu 9012 ile biten"). The LLM may echo Turkish examples; Hindi frustration is undetected.
9. **Two things are claimed but not done.** Complaint: `complaint.py:24-31` tells the citizen the complaint "has been recorded and assigned a reference number" — nothing is persisted, no API call, no reference generated; `profile`/`last_msg` extracted (L17,22) and unused. Escalate: `_log_handoff` accepts `summary` but never sends it (`escalate.py:72-79` posts only session/reason/language), so the operator summary is generated, logged to file (L146), and lost.
10. **TTS number rule vs deterministic replies.** Prompts forbid digits (`system_prompt_en.md:70-72`, `faq_answer.py:30-33`), but deterministic nodes speak raw digits/ISO dates/refs: counts and refs (`document_request.py:130-131`, `document_status.py:59-60`), Hindi branches use raw `appointment_date`/`appointment_time` (`appointment_book.py:208-209,254,282`, `appointment_cancel.py:119,143,169`, `appointment_list.py:64,74`) while English branches use spoken formatters. `utils.format_date_spoken` also omits the year despite its docstring promising "twenty twenty-six" (`utils.py:12,17`).
11. **Language handling is binary and inconsistent.** Anything not `"en"` is Hindi in most nodes (`complaint.py:24-31`, `status_check.py:104,130`), but service-name selection uses `language == "hi"` else English (`appointment_book.py:192`, `document_request.py:122`), and `_extract_language` collapses everything non-`hi*` to `"en"` (`server.py:266-270`). A third language silently gets a mix. Gender defaults to male everywhere (`utils.py:47`, `server.py:428`) and `gender` isn't even in the `CitizenProfile` type (`state.py:40-47`).
12. **No timeouts/retries on LLM or RAG calls.** `ChatOpenAI` instances set only model/temperature; `faq_answer.py:83` Pinecone `search()` and all `_llm.invoke` calls can hang the turn (ElevenLabs will time out first). Sync `httpx` (5s timeouts, good) inside sync nodes called via `graph.ainvoke` (`server.py:512`) — fine if LangGraph threadpools sync nodes, but each turn serialises intent LLM → router LLM → node API/RAG/LLM.
13. **PII in logs despite the redaction filter.** `server.py:441` logs the full `citizen_profile` dict; `server.py:471` logs the user's original request; `escalate.py:146` logs operator summary (may contain name/ID, L135); `faq_answer.py:93` logs query text; `document_request.py:78` logs raw API error body. The filter only masks 12-consecutive-digit and `DD/MM/YYYY`-style patterns in `msg`/string args (`logging_config.py:23-38`) — spaced Aadhaar (`1234 5678 9012`), ISO DOB, names, refs pass through; exception tracebacks are not filtered at all.

---

## Root files

### `agent/__init__.py`, `agent/nodes/__init__.py`, `agent/tools/__init__.py`, `agent/prompts/__init__.py` (0 lines each)
- Purpose: package markers only. No exports; all imports use full submodule paths. No risk.

### `agent/config.py` (57 lines)
- Purpose: `AgentConfig` dataclass of env-backed settings for ElevenLabs/OpenAI/Pinecone/custom-LLM (L18-47) + `validate()` (L50-57). Only consumer is `deploy.py` (+ tests).
- Flow/deps: `load_dotenv()` at import (L14); each field reads env at construction via `default_factory` (correct — not frozen at import).
- Risks/dead: `validate()` checks only ElevenLabs key/agent id (L53-56) — OpenAI/Pinecone/custom-LLM absence passes. `openai_api_key`, `pinecone_*`, `default_language`, `max_auth_attempts`, `requires_auth` (L28-47) are read by nothing in `agent/` (comments L26-30 admit "future"/ISSUE-10). Default dataclass `repr` prints secret fields if the object is ever logged. Note test expects `default_language` default `"hi"` while code defaults `"en"` (L44) — stale test or stale code.

### `agent/state.py` (86 lines)
- Purpose: `Intent`/`AuthStatus`/`ApplicationStatus` literals (L15-37), `CitizenProfile` (L40-47), `AgentState` TypedDict (L50-86) with `add_messages` reducer (L58).
- Risks/dead: TypedDict is not runtime-enforced and server passes a partial dict (only `messages`/`language`, conditionally auth/profile/workflow — `server.py:498-506`), so required keys (`current_intent`, `completed_intents`, `prompt_version`, timings, rag fields) are absent until nodes set them; nodes survive via `.get`. `timing_service_node` (L77) is never written by any node. `prompt_version` (L85) never set/read. `CitizenProfile` lacks `gender` (used at `utils.py:47`, set at `server.py:428`) and marks everything optional (`total=False`), so "profile present" guarantees no field. `completed_intents` has no reducer — nodes must read-modify-write via `mark_completed`, fine in this linear graph.

### `agent/logging_config.py` (80 lines)
- Purpose: `PIIRedactionFilter` (L20-44) masking 12-digit numbers → `****last4` (L25) and `DD[/.-]MM[/.-]YYYY` → `**/**/YYYY` (L27); `get_logger(name)` (L48-80) attaching console + `data/agent.log` file handlers, INFO level.
- Side effects: first call per logger name creates handlers/file (L59-78); relative path (see cross-cutting #4). No rotation — `agent.log` grows unbounded. `propagate` left True, so records also bubble to root (duplicate lines if root configured, e.g. under uvicorn).
- Risks: filter mutates `record.msg`/`record.args` in place (L32-38) — with two handlers sharing one filter instance, second handler re-redacts already-redacted text (harmless here). Args handling converts only `str` args (L36): a dict arg (mapping-style `%` logging) becomes a tuple and breaks formatting; numeric args containing a 12-digit int are not redacted. Patterns miss spaced/dashed Aadhaar, ISO dates, phone, email, names. Any 12-digit number (e.g. a long reference) is masked — safe direction. Filter is on handlers, not logger, so records propagated to a root handler without the filter leak unredacted.

### `agent/graph.py` (138 lines)
- Purpose: builds LangGraph `StateGraph(AgentState)` (L106), registers 11 nodes (L109-119), edges `START→(entry_router)→intent_classify→service_router→(route_by_intent)→service node→END` (L122-132). `route_by_intent` maps intent→node, `faq`/`fee_inquiry`/`unknown`/default → `faq_answer` (L82-96). Optional checkpointer passthrough (L99-134); module-level `graph = build_graph()` (L138).
- Risks/dead: `entry_router` dead branch (cross-cutting #3); `WORKFLOW_NODES` (L36-47) only used by that dead check. Every turn is single-shot: multi-turn flows (slot selection, doc-type question) rely entirely on ElevenLabs resending full history and nodes re-deriving state from message text — no checkpointer in server use. `Intent` imported (L21) unused. Importing this module imports all nodes → all module-level LLM clients + loggers (cross-cutting #4).

### `agent/deploy.py` (187 lines)
- Purpose: CLI (`python -m agent.deploy [--version] [--dry-run]`, L177-187) that updates the ElevenLabs agent: English system prompt + system tools + optional custom-LLM URL else `gpt-4o` (L58-82), TTS `eleven_flash_v2_5` (L96-98), turn/silence timeouts (L100-104), 600s cap (L106-108), Hindi preset with only a Hindi `first_message` (L110-118). `deploy()` validates config, logs, exits 1 on missing config (L138-142), calls `agents.update` (L167-171).
- Risks/dead: **Hindi system prompt is never loaded** — `load_system_prompt(language="hi")` is called nowhere in `agent/`; the Hindi preset overrides only the greeting, so Hindi behaviour relies on the English prompt + language detection. Docstring/log claim Level-2 `backup_llm_config` fallback (L7-8,153) but no such field is set anywhere in the payload (L68-124) — if the custom LLM is down, ElevenLabs has no configured backup from this script. `temperature 0.7`/`max_tokens 5000` (L70-71) are not honoured by `server.py` (request fields ignored). No URL validation on `custom_llm_url`; `--dry-run` still requires valid ElevenLabs config (L139-142 before L157). `sys.exit` inside library function (L142); API errors unhandled (traceback). Workflow/auth subagents are dashboard-only (L163-165) — deploy can silently drift from dashboard state. `get_system_tool_configs` imported inline (L61) for no clear reason.

### `agent/server.py` (603 lines)
- Purpose: FastAPI app. Mounts `api/` routers (auth/handoff/services/twilio, L166-175) + `init_db` on startup (L180-182); serves citizen page at `/` and `/citizen` (L321-325); OpenAI-compatible `POST /v1/chat/completions` + `/chat/completions` (L354-592); `GET /health` (L595-603). Circuit breaker: 3 consecutive graph failures → 60s of Level-1 direct-OpenAI fallback (`gpt-4o-mini`, L54-99,277-314). Security: CORS allowlist (L127-145), security headers (L148-160), per-IP chat guard 20/min (L327-337), trusted-client secret gate (L339-349).
- Flow: validate history ≤40 msgs, ≤4000 chars each, roles ∈ user/assistant/system, ≥1 non-empty user msg (L358-364) → language from extra_body (L366) → trusted? take auth/profile from extra_body : force unauthenticated + strip system msgs (L367-374) → parse `[NODE:]` + `Citizen name/ID/Application ref/status` from first-2 system msgs (L382-441, gender DB lookup L431-440) → post-auth artifact heuristic may replace history with original request (L446-472) → stream: role chunk, optional "Let me check that for you." buffer (L486-489), graph `ainvoke` or Level-1 (L491-512), tool-call delta if present (L520-536), content split into sentences with 80ms gaps (L542-554), analytics `ConversationLog` insert (L559-581), finish + `[DONE]` (L588-590).
- Good: untrusted callers cannot assert auth/profile/system (L370-374); constant-time secret compare (L349); conversation-id sanitisation (L240); proxy headers only trusted if env says so (L330); input caps (L358-364).
- Risks/bugs:
  - `slowapi` limiter configured (L107-118) but no `@limiter.limit` decorator and no `SlowAPIMiddleware` anywhere — the 60/min default never applies; only the hand-rolled 20/min guard works. `_chat_hits` dict (L319) never evicts IPs — unbounded memory growth; in-process only (per-worker limits).
  - Name-only authentication (L420) and full-profile logging (L441): cross-cutting #5/#13. Regexes truncate multi-word names (`\w+`, L415) and any ref with other characters (L417).
  - Buffer phrase is English even for Hindi callers and is spoken before knowing success (L486-489) — failure then reads "Let me check… Something went wrong."
  - Circuit breaker: globals without locks (L56-57), per-process; `_cb_is_open()` mutates state and is called 3× per request + by `/health` (L97,486,491) so health checks can reset it; success recorded even when graph returns no messages (L516-517 then L556); Level-1 failures don't feed the breaker. Health reports "healthy" whenever breaker closed, regardless of DB/OpenAI/API state (L595-603).
  - Not real streaming: full graph runs before first content chunk (L512); sentence split regex (L547) breaks on abbreviations/decimals/refs and doesn't split Hindi danda `।`; `content` assumed `str` — list content would crash at L543 after tool chunks may already be sent.
  - Request fields `model`/`temperature`/`max_tokens`/`stream`/`tools` accepted but ignored (L191-198); always SSE even if `stream=false`. `tools` from ElevenLabs never forwarded to graph — tool calls only originate from `escalate`'s hardcoded dict.
  - DB sessions not closed on exception (gender lookup L434-440, analytics L561-581: `close()` after `commit()`, no `finally`) — connection leak on error. Bare `except: pass` at L439-440 hides DB failure (gender silently male).
  - Post-auth heuristic (L446-472): any authenticated conversation >8 msgs whose last user msg ≤4 chars (e.g. "haan", "okay", slot pick "2") discards all history except the first non-auth-looking user message — can resurrect a stale original request mid-conversation and lose slot-selection context that `appointment_book` needs.
  - `citizen_page` (L323-325) `FileResponse` on a path computed from `__file__` (L318) — 500 if `frontend/index.html` missing; no existence check. Deprecated `@app.on_event("startup")` (L180). HSTS header sent even over plain HTTP (L159). `_stream_text_as_chunks` (L216-227) dead code. Inline imports (`re` L402/546, `asyncio` L487/544, `time` L205/510) — style only. Analytics `message_count` counts post-strip messages for untrusted (L569 vs L374).

## `agent/nodes/`

### `nodes/utils.py` (63 lines)
- Purpose: `format_date_spoken` YYYY-MM-DD → "April 16th" (L11-19, ordinal logic L16 correct incl. 11-13), `format_time_spoken` HH:MM → "8 AM"/"twelve PM" (L22-36, drops minutes — "14:30" → "2 PM", wrong if slots have minutes), `get_honorific` Mr./Ms./Shri/Smt. + first name (L39-54), `mark_completed` append-if-absent (L58-63).
- Risks: docstring promises year in words, code omits year (L12 vs L17) — ambiguous for far dates. Honorific assumes binary gender, default male (L47-53); empty first name yields "Mr. ". Both formatters return raw input on parse failure (L18-19,35-36) — raw ISO then spoken by TTS. No Hindi date/time formatting at all (root of cross-cutting #10).

### `nodes/intent_classify.py` (82 lines)
- Purpose: GPT-4o temp 0 (L49) classifies full history (system excluded, L64) into one intent via `INTENT_SYSTEM_PROMPT` (L16-47) with careful follow-up/topic-change rules (L37-45). Empty history → `unknown` (L55-56); invalid LLM output → `faq` (L79); records `timing_intent_classify` (L70,82).
- Risks: full-history prompt every turn — cost, latency, and PII (auth artifacts: DOB, Aadhaar fragments) sent to OpenAI each turn; grows until server's 40-msg cap. `response.content.strip()` (L71) crashes if content is a list. No `unknown` in valid list (L73-77) so model can never return it. Turkish examples (L28-31). Prompt-injection surface: user text is history, classifier may be steered ("classify as escalate") — impact bounded to routing. `import time` inline (L61).

### `nodes/service_router.py` (48 lines)
- Purpose: GPT-4o temp 0.7 (L20) generates a natural acknowledgement from history using `ROUTER_PROMPT` (L22-30), returns it as a message (L41-48).
- Risks/dead: output discarded by server (cross-cutting #2) — pure cost/latency/failure surface. Prompt says "You are Praveen" (L22) — a person's name, inconsistent with SevaSarthi identity in prompts/FAQ; if this text ever were surfaced it misidentifies the agent. Claims "citizen has been authenticated" (L23) unconditionally, including unauthenticated public chat. Unused imports `AIMessage`, `HumanMessage` (L12).

### `nodes/status_check.py` (317 lines)
- Purpose: richest node. Profile gate (L196-205); resolves `citizen_id` via app-ref lookup if missing (L212-216); fetches all applications (L219); if >1 and last user msg names a service (en/hi/raw substring, L230-257) → detail for that one; if >1 → spoken list + "which one?" (L259-276); if 1 → detail (L278-281); if 0 → detail built from profile fallback (L283-295). `_build_detail_message` (L94-186) branches per status; `additional_docs_needed` and `rejected` chain to RAG (`_rag_lookup`, top_k=2, score>0.3, L60-65,106-149) with hardcoded 30-day appeal fallback (L141,149). Sets `tool_chain_triggered`/`api_calls_count` analytics (L297-317).
- Risks: substring selection matches first app whose service name appears anywhere — "passport" in "not passport, ID card" picks passport; empty-string service names: `_normalize("") in msg` is always True, so an app with unknown `service_type` (svc_hi/svc_en default `""`, L239-240) matches any message and short-circuits selection (same bug pattern in `appointment_cancel.py:106-110`). Selection only attempted when >1 apps and re-fetches everything each turn. RAG `search()` exceptions unhandled → whole turn fails (L62). `notes`/`office` from API spoken verbatim (L115-119 etc.) — if notes contain digits/markdown/internal text, TTS reads it. Fallback path speaks status for empty service type: "your  application status is unknown" (L177,288). `ref`/`last_updated` extracted (L97,101) never used. Marks intent completed even when it only asked "which application?" (L313) and when unauthenticated (L202) — `completed_intents` semantics unreliable. Language test inconsistent: `language != "en"` → Hindi names (L104) but `language == "en"` branches (L112) and rejected-query `!= "hi"` (L130).

### `nodes/appointment_book.py` (292 lines)
- Purpose: multi-turn booking. Profile gate (L166-175); detect service from last-4 human msgs by keyword (L66-77, tables L26-51); none → ask which service, not completed (L183-190); conflict check for existing confirmed same-service appointment (L196-216); fetch slots (L219); no slots → apologise (L222-234); if slots previously offered (heuristic scan for "option"+"which/कौन सा" in any AI msg, L150-157) and last msg selects one (ordinal keywords L54-58,138-140, or date/office substring L143-145) → POST booking with `preferred_date=selected["date"]` (L240), confirm/fail (L243-271); else list slots as "Option i: … Which one would you prefer?", not completed (L273-292).
- Risks/bugs:
  - Slot identity lost: only the date is sent to the API (L240), not slot time/office/id — API may book a different time/office than the option the citizen picked, and confirmation speaks the API-returned values (L244-251) which may differ from what was offered.
  - `SLOT_KEYWORDS` substring matching (L138-140): `"1" in "10 baje"` selects option 1; `"do"` (Hindi "two") matches inside English words ("doctor", "done"); `"ek"` matches inside words too; iteration order means "first" vs "1" conflicts resolve by dict order, not position in sentence. Only 3 slots selectable by ordinal; slots beyond 3 listed but unselectable except by date/office text.
  - `_slots_were_offered` scans **all** history (L152-157) — once slots were ever offered, any later booking turn with an ordinal-looking word books immediately without re-offering; Hindi offer text contains "विकल्प" not "option" (L282), so Hindi flow depends on "कौन सा" (L283) plus literal "option" — which Hindi message lacks → `_slots_were_offered` returns False for Hindi, selection never triggers, slots re-listed forever. (English L277-278 contains both.) This is a hard Hindi-flow break.
  - Service detection: keyword `"id"` (L37) substring-matches many English words ("consider", "provide" contain "id"… "provide" yes) → false `id_card`; detection uses only current-language keywords (L73) so Hinglish/code-switched speech misses; scans last 4 messages including stale earlier requests (L68) and returns first match in table order per message, not best match.
  - `citizen_id=None` still books (L240) if profile exists without ID. Conflict check silently skipped when `citizen_id` falsy (L196) or fetch fails (L80-88 returns []). Error detail from API logged but citizen gets generic retry text (L114-119,257-262); duplicated phrase "try again later or please try again after some time" (L225,259).
  - Hindi confirm/list/conflict use raw ISO date/time (L208-209,254,282); English uses spoken formatters. `error` variable unused beyond truthiness (L240).

### `nodes/appointment_list.py` (83 lines)
- Purpose: profile gate (L36-45); fetch appointments (L50); speak none/one/many (L52-74) with raw `service_type`/`status` strings (no name localisation, unlike sibling nodes).
- Risks: API failure ≡ "no appointments on record" (L19-28,52-55). Direct indexing (L60-70). Hindi branch raw date/time/status in English (L64-65,74). `api_calls_count` counts attempt even on failure (L82) — consistent with other nodes, noted once here.

### `nodes/appointment_cancel.py` (173 lines)
- Purpose: profile gate (L67-76); fetch + filter confirmed (L81-82); none → say so (L84-93); >1 and last msg names a service → DELETE that one (L102-132); exactly 1 → DELETE it immediately (L134-156); >1 no match → list + ask which (L158-173, not marked completed).
- Risks: **no confirmation step** — a single confirmed appointment is cancelled on intent classification alone (L134-136); a misclassified "cancel" (or "don't cancel") destroys the booking. Same empty-string substring match bug as status_check (L106-110). DELETE success = HTTP 200 only (L54-55); 204 would report failure after actually cancelling. No-match list return omits `completed_intents` (L173) — inconsistent with sibling returns. Duplicated success/failure message blocks (L113-124 vs L138-148).

### `nodes/document_request.py` (153 lines)
- Purpose: profile gate (L91-100); detect doc type from last-4 human msgs (L53-65, tables L20-45); none → ask, not completed (L108-118); else POST `/documents/request` (L68-82,121) and speak ref + estimated days (L124-144).
- Risks: no confirmation before creating a request; keyword false positives — `"address"` → residence cert (L31), `"birth"` (L25), `"marriage"` (L37) match questions *about* documents, and intent misroute then creates a real request. Current-language keywords only (L61). `citizen_id=None` POSTed (L121). API error body logged raw (L78). Ref/days spoken as digits (L130-131). Duplicate-request protection: none in node (depends on API).

### `nodes/document_status.py` (81 lines)
- Purpose: profile gate (L36-45); fetch document requests (L50); speak none/one/many with raw `document_type`/`status`/ref/days (L52-72).
- Risks: failure ≡ none (L19-28,52-55); direct indexing (L59-72); English branch ends items with Hindi danda `।` (L68) — copy-paste; no localisation of type/status in either language; digits spoken raw.

### `nodes/faq_answer.py` (118 lines)
- Purpose: last human msg as query (L72-80, default "general information"); Pinecone `search(top_k=5)` (L83); if top score ≥0.3 (L23,86) inject `format_context` else no-context instruction (L86-93); GPT-4o temp 0 (L21) answers with `RAG_SYSTEM_PROMPT` (L25-58: TTS rules, grounded-only, edge cases L44-52); returns rag analytics (L107-118). Also the sink for `faq`/`fee_inquiry`/`unknown` intents.
- Risks/dead: Turkish examples + `NO_RESULTS_TR`/`NO_RESULTS_EN` defined, never used (L60-64) — no-results case still goes to LLM (L92,102-105), so the canned safe reply is bypassed and LLM may improvise despite L42. Identity conflict: prompt names agent SevaSarthi (L25) but robot-question rule says "Introduce yourself honestly as Praveen" (L48). Only latest message sent to LLM (L102-105) — follow-up questions ("aur uske liye kya chahiye?") lose context; RAG query likewise context-free. `search()` exception unhandled (L83) → graph failure → circuit breaker; with Pinecone unconfigured this node always fails, taking `unknown`/`fee_inquiry` with it. Unused imports `load_system_prompt`, `get_latest_version`, `AIMessage` (L10,14). `api_calls_count: 0` (L117) despite Pinecone+OpenAI calls. `mark_completed(state, current_intent)` (L114) can record `unknown`/`fee_inquiry` as completed. Threshold `>=` here vs `>` in status_check (L86 vs `status_check.py:63`) — trivial inconsistency. Query logged (L93, first 50 chars).

### `nodes/complaint.py` (40 lines)
- Purpose: returns canned en/hi "recorded + reference + 3 business days" message (L24-31), marks completed, `api_calls_count: 0` (L35-40).
- Risks: **false confirmation** — nothing recorded anywhere (cross-cutting #9); no profile check, so unauthenticated complaints also "recorded"; `profile`/`last_msg` unused (L17,22); any non-`en` language gets Hindi (L24-31). If a citizen later asks for the reference, none exists.

### `nodes/escalate.py` (174 lines)
- Purpose: LLM empathetic transfer message (L118-123, prompt L35-48); LLM operator summary from last 10 msgs (L56-69,126) prefixed with citizen honorific/ID (L132-135); reason = frustration keyword scan else caller_request (L84-101,129); POST `/handoff` (L72-81,138-143); if `ENABLE_PHONE_TRANSFER=true` (read once at import, L31) attach `transfer_to_number` tool call with hardcoded number (L148-165).
- Risks: summary never sent to API (cross-cutting #9); `session_id` is first 20 chars of first message content (L139) — not an ID, may contain PII, collides across citizens; summary + citizen ID logged (L135,146). Transfer number is Turkish `+90…` (L30), not env-configurable. Frustration words Turkish/English only (L96-97) — Hindi abuse undetected, reason analytics wrong. Two sequential LLM calls; first unguarded (L119) so LLM failure kills escalation exactly when citizen is angry; summary call is guarded (L61-69). `api_calls_count: 1` even if handoff POST failed (L173). Tool-call dict hand-built in `additional_kwargs` (L149-165) — server forwards it (L520-536) but ElevenLabs-side tool `transfer_to_number` is excluded from deploy (`schemas.py:18`), so enabling transfer without dashboard config likely no-ops or errors platform-side.

## `agent/tools/`

### `tools/aadhaar.py` (117 lines)
- Purpose: deterministic helpers — `normalize_aadhaar_input` strips non-digits (L26-35), `extract_partial_aadhaar` full/last/first/partial hints (L38-70), `validate_aadhaar` 12-digit/first≠0/not-all-same/not-placeholder (L73-104), `mask_aadhaar` `****last4` (L108-117). Used by `api/auth.py`, not by any node.
- Risks: docstring claims "no public checksum" (L10,76) — Aadhaar actually uses a Verhoeff checksum; format-only validation accepts many invalid numbers (auth then depends on DB match). First digit rule: real Aadhaar never starts with 0 **or 1**; code rejects only 0 (L94-95). Placeholder list (L101) partly unreachable (`000…`/`111…`/`999…` already caught L94-98). `extract_partial_aadhaar` regexes (L57,62) capture the count itself: "antim 4 ank 9012" → group `4`, returns `("4","last_digits")` instead of `9012` — docstring example (L42) does not work as written; also "aakhri" not recognised. `normalize` keeps digits from anywhere — "mera number 98… hai, aadhaar 1234…" concatenates unrelated digits. Turkish docstring remnant (L17).

### `tools/app_ref.py` (26 lines)
- Purpose: `validate_app_ref` against `^\d{4}-[A-Z]{2}-\d{4}$` after strip/upper (L9,21-26). Used by `api/auth.py`.
- Risks: format-only (any year/letters pass, e.g. `9999-ZZ-9999`); voice input with spaces ("2024 TR 0001") rejected — no normalisation beyond case/trim.

### `tools/date_parser.py` (106 lines)
- Purpose: `normalize_date` → `DD/MM/YYYY` from numeric (L69-72), day-monthname-year (L75-80), monthname-day-year (L83-88), year-monthname-day (L91-96), ISO (L99-102); month map Devanagari + transliteration + English (L21-46); ordinal suffix strip (L66); bilingual error (L105-106). Used by `api/auth.py` for DOB.
- Risks: **no range/calendar validation** — `99/99/9999`, `31/02/1990` pass through normalised (L69-72); downstream DB string-match just fails auth with no useful error. Patterns use `re.match` without end anchor — trailing garbage accepted; numeric pattern tried before ISO, so `1990-03-15` first matches pattern 1 as day=19? No: `\d{1,2}` then separator — `1990-…` fails pattern 1 (third char `9` isn't separator) and reaches ISO (L99) correctly. Ambiguous `03/04/1990` assumed DD/MM (documented, L13). Month abbreviations (`jan`, `feb`, `sept`) mostly missing (only `jun`/`marc`, L27,33); Hindi transliteration variants limited. `ALL_MONTHS = dict(HINDI_MONTHS)` (L49) is a pointless copy — English names already inside `HINDI_MONTHS`. Spoken-number dates ("pandrah march…") unsupported (acknowledged L10).

### `tools/schemas.py` (41 lines)
- Purpose: ElevenLabs system-tool configs `transfer_to_number` (L10-19, `_deploy: False`, empty transfers), `end_call` (L20-25), `language_detection` (L26-31); `get_system_tool_configs()` filters `_deploy=False` (L35-41). Consumed by `deploy.py:61-62`.
- Risks: returned dicts are the module-level originals (L41) — caller mutation would corrupt the registry. `_deploy` is a private key that would be sent to ElevenLabs if a tool with `_deploy: True` were added. Transfer tool present-but-disabled while `escalate.py` can emit its tool call (see escalate note) — config/code mismatch.

## `agent/prompts/`

### `prompts/loader.py` (49 lines)
- Purpose: `load_system_prompt(language, version)` reads `prompts/<version>/system_prompt_<language>.md` (L14-35), `list_versions()` dirs starting with `v` (L38-43), `get_latest_version()` last sorted (L46-49), default `v1.0` (L11).
- Risks: `version`/`language` interpolated into path unsanitised (L27) — `version="../../.."` path traversal if ever caller-controlled (currently only CLI/env-adjacent callers). Lexical sort: `v10.0` < `v2.0`, so "latest" breaks at double digits (L40-49). No caching — file read per Level-1 fallback call (`server.py:286`) and per deploy; fine at this scale. `list_versions` includes `__pycache__`? No — must start with `v` (L42), but any stray `v*` dir counts.

### `prompts/v1.0/system_prompt_en.md` (76 lines)
- Purpose: ElevenLabs/native-LLM system prompt: identity SevaSarthi, Indian English primary/Hindi second (L5), services (L20-26), flow incl. last-4-Aadhaar+DOB+father-initial verification, never full Aadhaar (L32), guardrails (L38-44), edge cases (L56-65), voice rules — no formatting, numbers/times as words, 2-3 sentences (L69-72).
- Risks/gaps: services list omits appointment list/cancel and document-status that the graph supports (L20-26) — native-LLM fallback won't offer them. No instruction for `[NODE:xxx]` markers or `Citizen name:` dynamic variables that `server.py:409-418` parses — that contract lives only in dashboard config, invisible in repo. Verification described (L32) is not implemented in `agent/` at all (auth is dashboard/`api/` side); prompt alone doesn't enforce it when custom LLM bypasses workflow. "Route to correct department" (L9,43,52) with no department data — invites hallucinated routing in fallback mode.

### `prompts/v1.0/system_prompt_hi.md` (73 lines)
- Purpose: Hindi mirror of the English prompt (identity L5, services L20-26, flow L30-34, guardrails L38-44, edge cases L54-63, voice rules L67-69), respectful "आप" register (L5).
- Risks/gaps: same service-list and `[NODE:]`/dynamic-variable gaps as English. **Never loaded by any code** (deploy loads only `en`; server fallback loads by request language, so it is reachable only via Level-1 fallback `server.py:286` when language=`hi`). Minor divergence: English L44/L64 promise immediate transfer on anger; Hindi L44/L62 say offer/connect — behaviour differs by language. Greeting example (L73) matches `deploy.py:37`.

## Dead / unused inventory (within `agent/`)

- `graph.entry_router` workflow branch + `WORKFLOW_NODES` effect (`graph.py:36-72`); `state.timing_service_node`, `state.prompt_version` (`state.py:77,85`); `config` fields L28-47 except ElevenLabs/custom-LLM; `server._stream_text_as_chunks` (`server.py:216-227`); slowapi limiter (`server.py:107-118`); `faq_answer.NO_RESULTS_TR/EN` + unused imports (`faq_answer.py:10,14,60-64`); `service_router` unused imports (L12) and effectively its whole output; `complaint.profile/last_msg` (L17,22); `escalate._log_handoff(summary)` param (L72); `status_check.ref/last_updated` (L97,101); `date_parser.ALL_MONTHS` copy (L49); Hindi system prompt in deploy path. `tools/aadhaar.py`, `app_ref.py`, `date_parser.py` are live via `api/auth.py` despite no node using them.


---

# Part: API, dashboard, RAG

# Line-by-Line Code Analysis — `api/`, `dashboard/`, `rag/`

> Scope: every source file in `api/`, `dashboard/`, and `rag/` under
> `~/workspace/sevasarthi_fix`, read line by line. `__pycache__/*.pyc`
> files are compiled artefacts, not source, and are excluded.
> This is a read-only analysis: no existing file was edited.
> Line references are `file.py:LINE` (or `LINE–LINE`) against the
> versions read on 26 Dec 2026.
>
> Severity tags used below: **[BUG]** wrong behaviour today,
> **[RISK]** security/privacy/data-loss exposure, **[DEAD]** unused or
> unreachable code, **[SMELL]** maintainability/consistency issue.

## Inventory (15 source files, 3,302 lines)

| File | Lines | One-line purpose |
|---|---|---|
| `api/__init__.py` | 0 | Empty package marker |
| `api/server.py` | 37 | Standalone FastAPI app wiring auth+handoff+services |
| `api/models.py` | 184 | SQLAlchemy models, engine, session factory |
| `api/auth.py` | 361 | Identity verification (Aadhaar+DOB, app-ref, voice webhook) |
| `api/services.py` | 461 | Applications, appointments, documents, erasure, catalog |
| `api/handoff.py` | 217 | Human handoff + unauthenticated guest FAQ |
| `api/twilio_webhook.py` | 106 | ElevenLabs/Twilio caller personalisation |
| `api/seed_data.py` | 327 | Fictional Indian seed data + seeding CLI |
| `dashboard/__init__.py` | 2 | Comment-only package marker |
| `dashboard/app.py` | 779 | Streamlit analytics dashboard (9 pages) |
| `dashboard/insights.py` | 146 | GPT-4o insight generation over metrics + docs RAG |
| `rag/__init__.py` | 2 | Comment-only package marker |
| `rag/chunker.py` | 143 | Markdown → overlapping chunks |
| `rag/embed.py` | 189 | Chunk → OpenAI embeddings → Pinecone (citizen KB) |
| `rag/embed_elevenlabs.py` | 179 | Same pipeline for ElevenLabs docs (separate index) |
| `rag/retriever.py` | 159 | Pinecone query + LLM/TTS context formatting |

Dependency shape (within scope): `api/server.py` → `auth`, `handoff`,
`services`, `models`. Every `api/*` module → `api/models.py` and
`agent/logging_config.get_logger` (outside scope). `api/auth.py` →
`agent.tools.aadhaar`, `agent.tools.app_ref`, and lazily
`agent.tools.date_parser` + `api.seed_data`. `rag/embed.py` →
`rag/chunker.py`. `dashboard/app.py` → raw SQL against the tables in
`api/models.py` (no ORM import) and lazily `dashboard/insights.py`.
`dashboard/insights.py` and `rag/embed_elevenlabs.py` share the
ElevenLabs Pinecone index by env-var convention only.

---

# Part 1 — `api/`

## 1.1 `api/__init__.py` (0 lines)

- **Purpose:** makes `api` a package so `api.server`, `api.models`
  etc. import as absolute modules.
- **Key logic:** none; the file is empty.
- **Dependencies / side effects:** none.
- **Risks:** none. Note the whole codebase assumes the repo root is
  on `sys.path` (absolute imports like `from api.models import …`);
  running any module from inside `api/` will fail.

## 1.2 `api/server.py` (37 lines)

- **Purpose:** standalone FastAPI entry point for the mock government
  backend (`uvicorn api.server:app --port 8001`, L4–6).
- **Key logic:**
  - L8–14: imports `asynccontextmanager`, `FastAPI`, the three
    routers, and `init_db`.
  - L17–20: `lifespan` runs `init_db()` once at startup, then yields.
    No shutdown work.
  - L23–28: app metadata — title, version `0.1.0`, description
    honestly says "Mock government backend".
  - L30–32: mounts `auth_router` (`/auth/*`), `handoff_router`
    (`/handoff`, `/guest/info`), `services_router` (root-level paths).
  - L35–37: `GET /health` returns `{"status": "ok"}`.
- **Dependencies:** `fastapi`, `api.auth/handoff/services/models`.
  Importing this module transitively imports `agent.logging_config`
  and `agent.tools.*` (via `api/auth.py`), so the "standalone" API
  cannot run without the `agent/` package present.
- **Side effects:** at import time, `api/models.py` creates the DB
  engine; at startup, `init_db()` creates tables. No seeding — a
  fresh standalone boot serves an empty database (auth always fails,
  no offices → no appointment slots).
- **Risks / bugs / dead code:**
  - **[BUG] Twilio router not mounted.** `api/twilio_webhook.py`
    exists but is never included here (only `agent/server.py`
    includes it — verified by grep). Run standalone, `POST
    /twilio/inbound` is a 404. Either mount it or document that
    this entry point is partial.
  - **[RISK] No middleware at all:** no CORS, no authentication, no
    rate limiting, no request-size limits. Every router mounted
    here is publicly callable as-is (see §1.4/§1.5).
  - **[SMELL]** `/health` is shallow — it returns ok even if the
    database is unreachable, so Render/uptime checks cannot detect
    a dead DB. (Contrast the deployed backend health shape recorded
    in project memory, which comes from `agent/server.py`.)
  - **[SMELL]** No `if __name__ == "__main__"` runner; uvicorn CLI
    only. Fine, but the docstring is the only run instruction.

## 1.3 `api/models.py` (184 lines)

- **Purpose:** single source of truth for persistence — SQLAlchemy
  ORM models for citizens, applications, auth audit, appointments,
  document requests, conversation analytics, offices; engine +
  session factory; `init_db()` / `get_db()`.
- **Key logic:**
  - L28: `load_dotenv()` at import.
  - L30–43: `normalize_database_url()` rewrites `postgres://` and
    plain `postgresql://` to `postgresql+psycopg2://` because the
    project ships psycopg2-binary, not psycopg v3. URLs already
    naming a driver, and SQLite URLs, pass through unchanged.
    Correct and well explained in its docstring.
  - L46–52: `DATABASE_URL` from env, default
    `sqlite:///data/citizens.db`; engine with `echo=False`,
    `pool_pre_ping=True`; `SessionLocal`; declarative `Base`.
  - L56–70 `Citizen`: `aadhaar_hash` unique+indexed (raw Aadhaar
    never stored), names, `father_name` default `""`,
    `date_of_birth` as **String** `DD/MM/YYYY`, `gender` default
    `"M"`, nullable indexed `phone_number` (E.164 comment),
    `language_preference` default `"en"`, `created_at`.
  - L73–87 `Application`: FK to citizens (indexed), unique indexed
    `application_ref`, free-text `service_type`/`status` (allowed
    values only in comments), `notes`, string dates, `office`.
  - L91–103 `AuthAuditLog`: timestamp, indexed `session_id`,
    `method`, `attempt_number`, `result`, nullable
    `citizen_id_hash`, `failure_reason`. Docstring: "No raw PII".
  - L106–118 `Appointment`: FK citizen, service, string
    date/time, office **name string** (not FK), status default
    `confirmed`.
  - L121–132 `DocumentRequest`: FK citizen, type, unique
    `request_ref` (`DOC-YYYY-NNNN` comment), status, estimated days.
  - L135–155 `ConversationLog`: analytics row per Custom-LLM
    request — intent, workflow node, auth status, plain integer
    `citizen_id` (**no FK**), language, timings, `rag_query`,
    `rag_score`, node/tool-chain/API-call columns (L152–155) that
    the dashboard's Node Details page depends on.
  - L159–170 `Office`: unique name, city default `"New Delhi"`,
    comma-separated `services` string, open/close `HH:MM`,
    `slot_duration_min` default 60.
  - L173–175 `init_db()`: `Base.metadata.create_all(engine)`.
  - L178–184 `get_db()`: generator yielding a session, closing in
    `finally`. Used as a FastAPI dependency everywhere.
- **Dependencies:** `sqlalchemy`, `python-dotenv`, env
  `DATABASE_URL`; psycopg2-binary in production.
- **Side effects:** **importing this module loads `.env` and creates
  an engine** (L28, L50). Any import — tests, seed script, auth
  webhook's lazy seed import — binds to whatever `DATABASE_URL`
  is set at first import; changing env later has no effect.
- **Risks / bugs / dead code:**
  - **[RISK] No migrations.** `create_all` only creates missing
    tables; it never adds new columns to existing tables. The
    L152–155 analytics columns therefore do not appear in a
    pre-existing production DB — which is exactly why
    `dashboard/app.py` defensively checks `"intent_classify_ms" in
    df.columns` etc. Schema drift is handled by reader-side guards,
    not by the schema owner.
  - **[SMELL] Stringly-typed domain:** dates (`DD/MM/YYYY` vs
    `YYYY-MM-DD` in different tables), times, statuses, service
    types, gender, language are all unconstrained `String`. No
    `CheckConstraint`, no `Enum`, no length limits (`String`
    without length is fine on Postgres/SQLite but documents
    nothing). Invalid values can only be caught in endpoint code —
    and mostly are not (see services).
  - **[SMELL] No relationships / no `ondelete`.** Referential
    cleanup is manual in `services.delete_citizen_data`;
    `ConversationLog.citizen_id` has no FK at all, so orphan
    analytics rows are possible if deletion is ever done elsewhere.
  - **[SMELL] Timezone-naive storage of aware defaults:**
    `default=lambda: datetime.now(timezone.utc)` (L70 etc.) writes
    tz-aware values into naive `DateTime` columns; Postgres
    `timestamp without time zone` silently drops the offset. The
    dashboard then compares against naive `datetime.utcnow()`
    (§2.2) — consistent only by accident, and IST display is
    impossible without knowing the convention.
  - **[SMELL] `get_db` has no rollback.** If an endpoint raises
    after `db.add()` but before `commit()`, the session is closed
    with a pending transaction; SQLAlchemy rolls back on close, so
    this is safe but implicit. Endpoints that commit mid-flow
    (auth audit) cannot be made atomic with later writes.
  - **[SMELL] SQLite default path is relative** (`data/citizens.db`
    relative to CWD) and the `data/` directory is not created here;
    starting uvicorn from the wrong directory either fails or
    silently uses a different empty DB. `pool_pre_ping=True` is
    meaningless for SQLite (harmless).
  - **[SMELL] `normalize_database_url` is duplicated verbatim** in
    `dashboard/app.py:66–79`. Two copies to keep in sync; the
    dashboard copy exists because the dashboard avoids importing
    `api.models` (which would also give it `load_dotenv`, see §2.2).

## 1.4 `api/auth.py` (361 lines)

- **Purpose:** caller identity verification for the voice agent.
  Three endpoints under `/auth`: Aadhaar+DOB (primary), app-ref +
  last name (secondary), and an ElevenLabs webhook variant using
  Aadhaar last-4 + DOB + father's initial (STT-friendly). Audit
  logging on the first two; progressive en/hi failure guidance.
- **Key logic:**
  - L14–24: imports; `validate_aadhaar`/`mask_aadhaar` from
    `agent.tools.aadhaar`, `validate_app_ref` from
    `agent.tools.app_ref`, models + `get_db`.
  - L28: router prefix `/auth`, tag `authentication`.
  - L33–74: Pydantic models. `AuthRequestAadhaar` /
    `AuthRequestAppRef` carry `session_id`, client-supplied
    `attempt_number=1`, `language="en"`. `AuthWebhookRequest`
    (L56–66) has only the three KBA fields — no session, no
    attempt, no language. `AuthResponse`: `is_error`, `message`,
    optional `citizen_profile` dict, optional `guidance`.
  - L80–82 `hash_aadhaar`: unsalted SHA-256 hex of the digit string.
  - L86–113 `_citizen_to_safe_profile`: looks up the citizen's most
    recent application (highest `id`) for ElevenLabs dynamic
    variables; returns `citizen_id`, `first_name`,
    `last_name_initial` (`"S***"`), `gender`, `language_preference`,
    plus `application_ref`/`application_status` when present.
  - L116–136 `_log_audit`: inserts `AuthAuditLog` and **commits
    immediately**.
  - L139–157 `_failure_guidance`: attempt 1 → retry; 2 → one more
    attempt + app-ref alternative; ≥3 → transfer to operator.
    English if `language == "en"`, Hindi (romanised) otherwise.
  - L163–218 `POST /auth/verify/aadhaar`: logs attempt; coerces
    language to `en`/`hi`; format-validates Aadhaar (12 digits, no
    checksum — comment L173); strips spaces/hyphens, hashes, looks
    up citizen; compares DOB by exact string equality after
    `strip()`; audits every outcome; success message
    `Welcome/Namaste, {first_name}.`
  - L222–293 `POST /auth/verify/webhook`: strips non-digits from
    last-4 and requires exactly 4; normalises DOB via lazily
    imported `agent.tools.date_parser.normalize_date`; father
    initial = first char upper, must be alpha; queries citizens by
    DOB, filters by father initial in Python; then — because only
    hashes are stored — **re-derives every seed citizen's full
    Aadhaar** via lazily imported `api.seed_data.generate_valid_aadhaar`
    + `SEED_CITIZENS` (L270–281) to find whose hash matches a
    candidate and whose last 4 match. All failures raise the same
    generic `401` (good anti-enumeration). Success always greets
    with Hindi "Namaste" (L291).
  - L296–361 `POST /auth/verify/app-ref`: format-validates ref,
    upper-cases it, finds application → citizen, compares last
    name case-insensitively; audits; same success shape.
- **Dependencies:** FastAPI, Pydantic, SQLAlchemy session,
  `agent.logging_config`, `agent.tools.aadhaar/app_ref/date_parser`,
  `api.models`, and (webhook only) `api.seed_data` — an unusual
  runtime dependency of a production endpoint on seed fixtures.
- **Side effects:** one committed `auth_audit_log` row per
  aadhaar/app-ref attempt (success or failure); info logs per
  attempt. Webhook writes **no** audit row.
- **Risks / bugs / dead code:**
  - **[RISK] No rate limiting or server-side lockout anywhere.**
    `attempt_number` is client-supplied (L42, L52) and only selects
    guidance text; a caller can send `attempt_number: 1` forever.
    The "3 attempts then transfer" policy exists only in prose.
    Combined with distinct failure messages — "Aadhaar number not
    found" (L194) vs "Date of birth did not match" (L205), "Application
    reference not found" (L326) vs "Last name did not match"
    (L348) — the two non-webhook endpoints are enumeration oracles
    for valid Aadhaar numbers / application refs. The webhook's
    single generic 401 shows the safer pattern was known.
  - **[RISK] Unsalted SHA-256 of a structured 12-digit number**
    (L80–82, duplicated in `seed_data.py:21–23`). Aadhaar space is
    small and structured; anyone with the DB (or the audit log's
    `citizen_id_hash`, which **is** the Aadhaar hash, L202/L211)
    can brute-force/reverse hashes offline. A keyed HMAC with a
    server secret would be the standard fix; at minimum the audit
    log should not store the same value used as the lookup key.
  - **[RISK] Webhook logs raw PII** (L236): last-4, full DOB, and
    father initial are written to the info log, contradicting the
    module docstring "No raw PII in logs or responses" (L6). The
    other endpoints log only session/attempt/language.
  - **[BUG] Webhook only works for seed citizens.** Matching is
    done by regenerating Aadhaars from `SEED_CITIZENS` (L274–281);
    any real citizen inserted by another path can never pass
    webhook auth, silently (generic 401). The comment at L269
    acknowledges the missing `last4_digits` column. It is also
    O(candidates × 23) hash computations per call — trivial at
    seed scale, wrong shape for production.
  - **[BUG] DOB format brittleness differs per endpoint.** Aadhaar
    path does exact string match against stored `DD/MM/YYYY`
    (L199–200) with no normalisation, so `15-03-1990` or
    `1990-03-15` from a client fails as "did not match" even when
    correct; webhook path normalises via `normalize_date`
    (L244–248). Same credential, different strictness.
  - **[SMELL] `citizen_id_hash` is overloaded:** in app-ref flow it
    stores `hash_aadhaar(application_ref)` (L344, L354) — a hash of
    a non-secret, guessable reference, misnamed in the audit trail.
  - **[SMELL] Inconsistent failure contract:** aadhaar/app-ref
    return HTTP 200 with `is_error: true`; webhook raises HTTP
    401. Callers (ElevenLabs dispatch vs agent tools) must handle
    both conventions.
  - **[SMELL] `citizen_id` in the profile (L102) is the sequential
    DB id**, and every `services.py` endpoint trusts a bare
    `citizen_id` with no token — auth here issues no credential,
    so "authenticated" state is purely conversational. See §1.5.
  - **[BUG, latent] `citizen.last_name[0]` (L104)** raises
    `IndexError` if `last_name` is ever empty string (column is
    `nullable=False` but `""` is allowed). Same pattern in
    `services.py:221,249`.
  - **[DEAD] `mask_aadhaar` imported (L22) but never used** in this
    file.
  - **[SMELL]** Webhook success greeting is Hindi-only (L291) even
    for `language_preference="en"` citizens; the other endpoints
    localise (L216, L359). Webhook also skips `_log_audit`, so
    dashboard auth metrics undercount the voice path entirely.

## 1.5 `api/services.py` (461 lines)

- **Purpose:** the citizen-services surface — application status,
  appointment slots/booking/cancel, document requests, DPDP-style
  erasure, and the bilingual service catalog with INR fees.
- **Key logic:**
  - L13–21: imports (`uuid`, FastAPI, models). Router has **no
    prefix** (L25) — paths are root-level (`/applications`, …).
  - L30–124: Pydantic models + `SERVICES_CATALOG` (L83–119): five
    services (passport ₹1500, id_card ₹100, driver_license ₹500,
    civil_registry ₹200, general_inquiry free/`requires_auth=False`)
    with Hindi+English names/descriptions; `SlotResponse` L121–124.
  - L128–167 `_generate_slots_for_office`: returns `[]` if the
    service is not in the office's comma-separated list; parses
    open/close `HH:MM`; walks the next 7 **business** days starting
    **tomorrow**, emitting slots every `slot_duration_min` minutes,
    skipping `(office, date, time)` triples in the booked set.
  - L170–187 `GET /appointments/slots/{service_type}`: loads all
    offices + all confirmed appointments, generates, sorts by
    `(date, time)`, returns **first 3** (voice-friendly).
  - L190–196 `ESTIMATED_COMPLETION`: static status→text map.
  - L201–227 `GET /applications/{ref_number}`: upper-cases ref,
    404 if absent, returns status + citizen first name, last-name
    initial, `citizen_id`, notes, dates, office.
  - L230–257 `GET /applications?citizen_id=`: 404 if citizen
    absent; all their applications, newest first. (Note: omits
    `citizen_id` in each item, unlike the single-lookup response.)
  - L261–338 `POST /appointments`: citizen must exist; past-date
    check via `date.fromisoformat`; duplicate check (same citizen+
    service+date+confirmed → 409); regenerates all slots, filters
    to `preferred_date` if given, books the earliest remaining
    slot, commits, refreshes.
  - L341–353 `GET /appointments/{citizen_id}`: list, no citizen
    existence check (unknown id → `[]`, unlike applications list).
  - L356–372 `DELETE /appointments/{appointment_id}`: 404 if
    absent, 409 if not `confirmed`, else sets `cancelled`, commits.
  - L375–388 `GET /documents/{citizen_id}`; L391–421
    `POST /documents/request`: citizen check, per-type estimated
    days map, ref `DOC-2026-{4 hex chars}`, status `processing`.
  - L424–454 `DELETE /citizens/{citizen_id}`: bulk-deletes document
    requests, appointments, applications, conversation logs, then
    the citizen; one commit; returns per-table counts. Auth audit
    logs deliberately retained (docstring L426–431).
  - L458–461 `GET /services`: returns the static catalog.
- **Dependencies:** FastAPI/Pydantic/SQLAlchemy, `api.models`,
  `agent.logging_config`. No auth dependency on any route.
- **Side effects:** DB writes on book/cancel/document/erasure;
  info logs including citizen ids and refs.
- **Risks / bugs / dead code:**
  - **[RISK — biggest in scope] No authentication or authorisation
    on any endpoint.** Anyone who can reach the API can: read any
    application by guessing/enumerating refs (L201, and the
    response leaks `citizen_id` + name + notes), list any citizen's
    applications/appointments/documents by sequential id
    (L230/L341/L375), book or **cancel anyone's appointment**
    (L261/L356), create document requests for anyone (L391), and
    **permanently erase any citizen** (L424) — the DPDP erasure
    endpoint itself is unauthenticated, so it is a data-destruction
    vector, not just a privacy feature. `requires_auth` in the
    catalog (L88–117) is descriptive metadata; nothing enforces it.
    This is survivable only while the API is reachable solely by
    the agent backend — that assumption is nowhere enforced or
    documented in code.
  - **[BUG] Double-booking race.** Slot availability is
    check-then-insert (L296–327) with no unique constraint on
    `(office, appointment_date, appointment_time)` and no locking;
    two concurrent requests can book the same slot. Same shape for
    the duplicate-appointment check (L282–293).
  - **[BUG] Booking window traps:** slots start tomorrow and cover
    7 business days (L146–151), so `preferred_date` = today passes
    the past-date check (L273: only `< today` rejected) but then
    matches no slot → misleading 409 "try a different date"
    (L309–310). Weekends and dates >7 business days out behave the
    same. An **invalid** date string is swallowed (L278–279
    `except ValueError: pass`) and also ends in that 409 instead
    of a 400. `preferred_date` is a required `str` (L47), so the
    `if request.preferred_date:` guards only matter for `""`.
  - **[BUG, latent] Slot generator can loop forever / overrun:**
    `slot_duration_min <= 0` makes the inner `while` (L153–163)
    never advance past close. A slot may also start before close
    and end after it (e.g. 16:30 + 60 min in a 17:00 office).
    `office.services.split(",")` (L138) does not strip spaces, so
    `"passport, id_card"` would never match `id_card`. Malformed
    `open_time` raises `ValueError` → 500.
  - **[BUG] Document ref collisions:** `DOC-2026-` + 4 hex chars
    (L401) is a 65,536-value space with a unique constraint and no
    retry — collisions surface as unhandled `IntegrityError` 500s,
    increasingly likely as requests accumulate (birthday bound:
    ~50% by ~300 requests). Year is hardcoded `2026`. Seed refs
    `DOC-2026-0001…0003` live in the same space.
  - **[SMELL] Unbounded queries:** all confirmed appointments are
    loaded to compute booked slots (L179, L296) — fine at demo
    scale, O(all bookings ever) per call in production; past
    confirmed appointments are never excluded.
  - **[SMELL] Inconsistent not-found semantics:** applications list
    404s on unknown citizen (L234–235); appointments/documents
    lists return `[]` (L344, L378). Single-application lookup
    tolerates a missing citizen row with `"Unknown"`/`"?***"`
    (L220–221) — masking FK corruption instead of surfacing it.
  - **[SMELL] Unvalidated free text:** `service_type` and
    `document_type` accept any string; unknown service simply
    yields no slots (409), unknown document type silently gets
    5 days (L408). Catalog ids are not used for validation.
  - **[DEAD] `datetime`/`timezone` imported (L14), never used.**
  - **[SMELL]** Fees are duplicated: catalog `fee_inr` here vs
    `FEE_SCHEDULE_INR` in `seed_data.py:39–44` (which is itself
    unused, §1.8) vs fee amounts embedded in seed application
    notes. Three places to drift.
  - **[SMELL]** Erasure retains `auth_audit_log` rows whose
    `citizen_id_hash` is the Aadhaar hash (§1.4) — linkable to the
    erased citizen by anyone who knows the Aadhaar, which weakens
    the "only hashed identifiers" justification (L430).

## 1.6 `api/handoff.py` (217 lines)

- **Purpose:** human-operator handoff logging and unauthenticated
  guest-mode FAQ (Hindi + English keyword matching).
- **Key logic:**
  - L29–54: request/response models. `HandoffRequest`
    (session, reason, auth_attempts, language), `HandoffResponse`
    (`transferred`, `message`, `queue_position`), guest models.
  - L59–64 `HANDOFF_REASONS`: four known reason codes → English text.
  - L68–137 `GUEST_FAQ`: six entries per language (hours, address,
    documents, fees, appointment, application status), each with
    keyword list, answer, source; appointment/status entries carry
    `requires_auth: True`. Answers point to UMANG/DigiLocker.
  - L141–154 `_find_faq_answer`: lower-cases the question, picks
    the FAQ list for the exact language (fallback English), returns
    the **first** entry with any keyword as substring.
  - L160–194 `POST /handoff`: resolves reason text, logs, writes an
    `AuthAuditLog` row with `method="handoff"`,
    `result="transferred"`, `failure_reason=<reason>`, commits;
    returns `transferred=True`, hardcoded `queue_position=3`,
    localised message (English vs Devanagari Hindi).
  - L198–217 `POST /guest/info`: keyword lookup; on no match,
    localised fallback offering verification/operator.
- **Dependencies:** FastAPI/Pydantic/SQLAlchemy, `api.models`
  (`AuthAuditLog`, `get_db`), logger. No RAG, no auth — by design.
- **Side effects:** one audit row per handoff; info logs (guest
  queries log language only, not the question — good).
- **Risks / bugs / dead code:**
  - **[SMELL] Docstring vs route mismatch:** module docstring says
    `GET /guest/info` (L5); the route is `POST` (L198).
  - **[SMELL] Mock transfer presented as real:** `transferred` is
    always `True` and queue position always 3 (L182, L191); no
    operator system is contacted. Acceptable for a mock, but any
    caller/UI trusting `transferred` is misled — the response does
    not mark itself simulated.
  - **[SMELL] Audit-table overloading:** handoffs are written into
    `auth_audit_log` with `failure_reason` holding the handoff
    reason (L170–177). Downstream, `dashboard/app.py` auth success
    rate excludes `transferred` rows (denominator success+failure)
    while `dashboard/insights.py` auth failure rate includes them
    in the denominator (§2.3) — the same table yields two different
    "auth failure rates".
  - **[BUG, minor] Language handling is inconsistent:** any
    `language != "en"` gets the Hindi handoff message (L184–188)
    and Hindi guest fallback (L214–217), but `_find_faq_answer`
    falls back to the **English** FAQ list for unknown languages
    (L144) — so `language="fr"` can return an English answer with
    a Hindi fallback. Hindi handoff message embeds the English
    `reason_text` untranslated (L187). Roman-Hindi guest questions
    mostly miss: the `hi` keyword lists are Devanagari except
    `"khula"`/`"open"` (L71), and `"open"` in the Hindi list means
    an English question with `language="hi"` matches hours.
  - **[SMELL] Substring keyword matching** (L147): first-match
    order dependence (a question mentioning both fees and documents
    gets whichever entry is earlier), and short English keywords
    false-positive (`"need"` L115, `"where"` L110, `"open"` L105
    inside other words/contexts). No stemming, no scoring.
  - **[SMELL]** `reason` is unvalidated free text stored verbatim
    (L166, L176) — arbitrary strings land in the audit table and
    are echoed into the user-facing message via `reason_text`
    fallback (L166, L185), a minor injection-into-TTS surface.

## 1.7 `api/twilio_webhook.py` (106 lines)

- **Purpose:** ElevenLabs personalisation webhook: on inbound
  Twilio call, look the caller up by phone number and return
  `conversation_initiation_client_data` — dynamic variables +
  first-message/language override. Known number → partial auth
  (Aadhaar last-4 only); unknown → full KBA (docstring L8–10).
- **Key logic:**
  - L31–36 `TwilioInboundRequest`: `caller_id`, `agent_id`,
    `called_number`, `call_sid` (all required strings).
  - L40–106 `POST /twilio/inbound`: exact-match lookup
    `Citizen.phone_number == caller_id` (L55); if found, builds a
    Hindi/English greeting asking for Aadhaar last-4 (L69–79) and
    returns `caller_name`, `caller_known="true"`, `citizen_id`
    (stringified), `language_preference`, plus agent override
    `first_message` + `language` (L81–95). If not found, returns
    only `caller_known="false"` (L101–106) — no greeting override.
- **Dependencies:** FastAPI/Pydantic/SQLAlchemy, `api.models`,
  logger. Mounted only by `agent/server.py`, not `api/server.py`
  (§1.2).
- **Side effects:** info logs containing the full caller phone
  number (L52, L99) and recognised citizen's first name (L66).
  No DB writes, no audit row.
- **Risks / bugs / dead code:**
  - **[RISK] No webhook authentication.** Nothing verifies the
    request actually came from ElevenLabs/Twilio (no signature,
    no shared secret). Anyone who can reach the endpoint can POST
    any `caller_id` and learn whether that number is registered,
    plus the citizen's first name, sequential `citizen_id`, and
    language (L83–88) — a phone-number enumeration + PII oracle
    that also feeds the unauthenticated `services.py` endpoints.
  - **[DEAD] `latest_app` is queried (L59–64) and never used** —
    the application context the comment promises ("for context")
    is not returned. Dead DB query on every recognised call.
  - **[BUG, minor] Language override uses the raw stored value:**
    `lang` is normalised for the greeting (L69), but
    `dynamic_variables.language_preference` (L87) and override
    `language` (L92) pass `citizen.language_preference` verbatim;
    an unexpected stored value (column is free text) would send
    ElevenLabs an invalid language while greeting in English.
  - **[SMELL] Exact phone match only:** no E.164 normalisation, so
    `09876500001` / `+91 98765 00001` / missing `+91` all miss and
    fall to full KBA. Seed phones are `+91…` (only 5 of 23 citizens
    have one), so the known-caller path is narrow by construction.
  - **[SMELL]** `agent_id`/`called_number` are required by the
    model but never read — if ElevenLabs ever omits one, the
    webhook 422s and personalisation silently fails.

## 1.8 `api/seed_data.py` (327 lines)

- **Purpose:** fictional Indian demo data + seeding CLI
  (`python -m api.seed_data [--reset]`). 23 citizens, 26
  applications, 6 offices, 5 appointments, 3 document requests.
- **Key logic:**
  - L21–23 `hash_aadhaar`: same unsalted SHA-256 as `auth.py`.
  - L26–35 `generate_valid_aadhaar(first_10)`: deterministic last
    two digits from weighted sums — explicitly **not** a real
    checksum (Aadhaar has no public one); always 12 digits given
    10 digit chars. This determinism is load-bearing: `auth.py`'s
    webhook re-derives Aadhaars from here (§1.4).
  - L39–44 `FEE_SCHEDULE_INR`; L49–73 `SEED_CITIZENS` tuples
    `(first_10, first, last, father, dob DD/MM/YYYY, lang, phone|None,
    gender)` — sequential `3100000001…23`, 16 `hi` / 7 `en`, only
    5 with phones; L77–179 `SEED_APPLICATIONS` (refs `2024-IN-NNNN`,
    mixed statuses, INR fees in notes, 2024–25 dates);
    L182–195 `SEED_OFFICES` as **module-level ORM instances**
    (Delhi/Mumbai/Bengaluru/Chennai/Hyderabad/Kolkata, 09:00–17:00
    except Bengaluru 08:00–16:00, 60-min slots);
    L198–204 appointments with day offsets relative to today
    (incl. one `-30` completed); L207–211 document requests.
  - L215–320 `seed(reset)`: if reset, bulk-deletes document
    requests → appointments → applications → citizens → offices
    (FK-safe order), commits, prints that analytics tables are
    preserved; `init_db()`; if citizens already exist and not
    reset, prints and returns; else inserts citizens, `flush()` for
    ids, applications, offices (`add_all(SEED_OFFICES)`), dynamic
    appointments, document requests, single `commit()`; prints a
    3-citizen sample (names + app refs, no Aadhaar).
  - L323–327 argparse CLI with `--reset`.
- **Dependencies:** `api.models` (incl. `Base`, `engine` — see dead
  code), `argparse`, `hashlib`. Importing it creates the engine via
  `api.models` side effects.
- **Side effects:** DB writes/deletes as above; stdout prints.
  `--reset` is destructive to the five seed tables.
- **Risks / bugs / dead code:**
  - **[BUG] Module-level ORM instances reused across sessions:**
    `SEED_OFFICES` objects (L182–195) are added via
    `db.add_all(SEED_OFFICES)` (L283). Calling `seed()` twice in
    one process (e.g. tests, or reset-then-seed in a REPL) re-adds
    instances already persistent/detached from the first session —
    SQLAlchemy can raise `InvalidRequestError`/identity conflicts,
    and after a reset-delete the same objects carry stale PKs.
    Constructing fresh `Office(...)` rows inside `seed()` avoids
    the whole class.
  - **[SMELL] Docstring/help drift:** `seed()` docstring says reset
    clears four tables and lists them without offices (L218–220),
    but code also deletes offices (L228) and the print says so
    (L231). CLI help says "Drop and recreate tables" (L325) — it
    deletes rows; schema is never dropped, so stale columns
    survive a "reset".
  - **[BUG, minor] Partial-seed trap:** the early return (L239–242)
    triggers on `Citizen.count() > 0` alone. If a previous run
    died after citizens committed (or offices were manually
    cleared), re-running without `--reset` refuses to repair the
    missing applications/offices, and slot booking then 409s
    forever. No `try/except`/rollback around the insert block —
    a mid-seed failure leaves the session to be closed by
    `finally` (L319–320) with uncommitted work rolled back, which
    is safe but unreported beyond the traceback.
  - **[SMELL] Seed data internal inconsistencies:** several
    applications sit at offices whose `services` list does not
    include that service — e.g. passport applications at
    "Passport Seva Kendra, Mumbai" whose services are
    `id_card,civil_registry` (L185–186 vs L93–95, L140–142,
    L152–154, L168–170), id_card at "Transport Office, Bengaluru"
    (`driver_license,passport`, L187–188 vs L136–138, L172–174).
    Harmless for status lookup; confusing if office/service
    consistency is ever asserted. Office naming is also odd:
    a *Passport* Seva Kendra not offering `passport`, an *Aadhaar*
    Seva Kendra offering it.
  - **[SMELL] Predictable credentials:** Aadhaar first-10s are
    sequential from `3100000001`, DOBs/father names are in this
    file, and the webhook auth (§1.4) accepts exactly these —
    anyone with repo access can authenticate as any seed citizen.
    Fine for fictional demo data; dangerous if seed data ever
    reaches a real deployment unchanged (the deployed backend was
    seeded, per project memory — so these 23 identities are live
    demo accounts and should be treated as public).
  - **[DEAD] `FEE_SCHEDULE_INR` (L39–44) is never read** anywhere
    (grep-verified); `Base` and `engine` imports (L18) are unused.
  - **[SMELL]** `generate_valid_aadhaar` assumes exactly 10 digit
    characters; non-digits raise `ValueError`, wrong length
    silently produces a non-12-digit result. Name overpromises
    ("valid") though the docstring is honest.

---

# Part 2 — `dashboard/`

## 2.1 `dashboard/__init__.py` (2 lines)

- **Purpose:** package marker; comments claim implementation in
  "ISSUE-19 through ISSUE-22" tracking call analytics, auth
  metrics, intent distribution, cost per call.
- **Risks:** **[SMELL] stale comment** — the dashboard is fully
  implemented in `app.py`, and there is no cost-per-call anywhere
  in it. The comment describes an old plan, not the code.

## 2.2 `dashboard/app.py` (779 lines)

- **Purpose:** Streamlit analytics dashboard over
  `conversation_logs` + `auth_audit_log`: Overview, Intents &
  Performance, Auth & Language, Knowledge Gaps, Conversation
  Flows (Sankey), Node Details, System Health, AI Insights, Logs.
  SevaSarthi ivory/navy/gold branding, "Boliye, Seva Sunegi".
- **Key logic:**
  - L18–26: imports; `sys.path.insert` of repo root so
    `dashboard.insights` imports when run as a script.
  - L28–64: page config + inline CSS/header via
    `st.markdown(unsafe_allow_html=True)` (static strings only).
  - L66–85: duplicated `normalize_database_url` (see §1.3) and a
    module-level engine from `DATABASE_URL` env, default SQLite.
  - L90–103: `load_conversation_logs` / `load_auth_audit_logs` —
    `@st.cache_data(ttl=30)`, `SELECT * … ORDER BY timestamp DESC`,
    **bare `except` → empty DataFrame**.
  - L106–130 `get_filtered_data`: stops the page with an info
    message if no conversation data; parses timestamps; applies
    sidebar date range (24h/7d/30d/all) to **conversation df only**;
    returns `(df, auth_df)`.
  - L136–198 `page_overview`: KPIs (requests, conversations, avg
    response, resolution/escalation rates where resolved =
    not-`escalate`), hourly volume line, turns-per-conversation
    (max `message_count`), pre-escalation intent breakdown.
  - L204–277 `page_intents`: intent distribution + summary table,
    response-time min/P50/P95/max + per-minute trend, node timing
    (classify avg/P95; service = total − classify) with column
    guards for newer schema.
  - L283–339 `page_auth`: authenticated vs unauthenticated
    requests, auth success rate + failure-reason/method charts
    from audit log, language distribution + per-language auth
    rate/response table.
  - L345–379 `page_knowledge`: RAG query count, avg score,
    low-score (<0.4) count/table (the knowledge gaps), score
    "distribution" chart.
  - L385–502 `page_flows`: per-conversation intent sequences;
    Sankey START → intents → END (self-transitions dropped,
    colour-coded nodes, Plotly imported inline L460); top-10 paths;
    entry/exit points; depth metrics.
  - L508–571 `page_health`: threshold anomalies — escalation
    >20%/>10%, avg latency >3000/>2000 ms, auth failure >30%/>15%,
    resolution <70%/<85%, hourly volume spike/drop — plus
    threshold metric row.
  - L577–600 `page_insights`: button → lazily imports
    `dashboard.insights.generate_insights(df, auth_df)`, renders
    priority-iconed recommendations.
  - L606–611 `page_logs`: latest 100 rows, 8 columns.
  - L617–740 `page_node_details`: per-node executions/avg/P95,
    tool-chain analysis + trigger rates, API-call volume; guards
    for `service_node_name`/`tool_chain_triggered`/`api_calls_count`
    columns.
  - L748–779 navigation: `pages` dict (9 entries), sidebar radio,
    date-range selectbox (`key="date_range"`, default All Time),
    auto-refresh checkbox, `pages[selection]()` dispatch.
- **Dependencies:** `streamlit`, `pandas`, `sqlalchemy`,
  `plotly` (flows page only), `dashboard.insights` (lazy),
  `DATABASE_URL` env. Reads tables owned by `api/models.py` via
  raw SQL — column names are an implicit contract.
- **Side effects:** creates an engine at import; every rerun may
  query the DB (30 s cache); AI Insights button triggers paid
  OpenAI/Pinecone calls via `insights.py`. No DB writes.
- **Risks / bugs / dead code:**
  - **[BUG] Auto-refresh is an infinite rerun loop** (L774–776):
    checking the box calls `st.rerun()` immediately with no sleep,
    so the app reruns continuously as fast as it can render,
    hammering the DB (mitigated only by the 30 s data cache) and
    pinning a CPU. A timed refresh (e.g. `streamlit-autorefresh`
    or sleep-then-rerun) is required; as written the feature is
    unusable.
  - **[BUG] Volume spike/drop checks the oldest hour, not the
    last** (L547–556): `groupby("hour")` sorts ascending, so
    `hourly_counts.iloc[0]` is the earliest hour in range; the
    anomaly labelled "Last hour" compares that against the mean.
  - **[BUG] NaN-to-int crashes:** `intent_table` (L222),
    `lang_table` (L336–337), `node_table` (L656–657),
    `tc_table` (L705) do `.round(0).astype(int)` on mean columns;
    if every `response_time_ms` for a group is NULL, the mean is
    NaN and `astype(int)` raises `ValueError`, crashing the page.
    Guards check the column overall, not per-group.
  - **[SMELL] Errors are indistinguishable from emptiness:**
    loaders swallow all exceptions (L94–95, L102–103), so DB down /
    wrong `DATABASE_URL` / missing table all render as "No
    conversation data yet" (L112). Note this module never calls
    `load_dotenv()` (unlike `api/models.py` and
    `dashboard/insights.py`), so a local `.env`-only
    `DATABASE_URL` is missed when Streamlit is launched directly —
    it silently falls back to the SQLite default and shows the
    empty state. On Render the env var is real, so production is
    unaffected.
  - **[SMELL] Auth data is never date-filtered** (L106–130 filters
    only `df`): Auth page, Health auth-failure rate, and Insights
    all mix all-time auth rows with date-filtered conversation
    rows. Selecting "Last 24 Hours" does not mean what the sidebar
    implies for those numbers.
  - **[SMELL] Metric definitions flatter the system:** resolution
    rate = share of requests whose intent is not `escalate`
    (L143–146, L513–516) — every non-escalated request counts as
    resolved, including failures and guest FAQs; health thresholds
    then judge that number. Turns-per-conversation uses max
    `message_count` (L169), trusting the writer's semantics.
  - **[SMELL] Time handling:** `datetime.utcnow()` (L118,
    deprecated in Python 3.12+) compared against DB timestamps
    that are tz-naive-by-accident (§1.3); no IST conversion
    anywhere, so hourly charts are UTC for an Indian service.
  - **[SMELL] Unbounded `SELECT *`** (L93, L101) loads both tables
    fully into memory every cache miss; Logs page then shows
    `head(100)` (L610) of an already-complete load, and assumes
    the 8 named columns exist (KeyError on old schema — unlike
    Node Details, no guard).
  - **[SMELL] Score "distribution"** (L367) bar-charts the raw
    `rag_score` series (one bar per query, index order), not a
    histogram — unreadable beyond a handful of queries.
  - **[RISK] No dashboard authentication:** anyone with the URL
    sees conversation logs, RAG query text (citizen questions),
    auth failure reasons, and can trigger paid GPT-4o insight
    generation. Acceptable only if the deployment URL is treated
    as a secret / access-controlled elsewhere — nothing in code
    enforces it.
  - **[SMELL]** Docstring (L4–12) lists 8 pages and omits Node
    Details (the 9th, L754); `use_container_width=True` is
    deprecated in newer Streamlit in favour of `width=`.

## 2.3 `dashboard/insights.py` (146 lines)

- **Purpose:** LLM insight engine — summarises conversation/auth
  metrics, retrieves ElevenLabs-docs context from Pinecone, asks
  GPT-4o for 3–5 JSON recommendations (rag/performance/pattern).
- **Key logic:**
  - L13–24: imports, `load_dotenv()`, index name from
    `PINECONE_ELEVENLABS_INDEX` (default `elevenlabs-docs`),
    embedding model constant.
  - L27–53 `_get_platform_context(query, top_k=3)`: returns `""`
    if no `PINECONE_API_KEY`; else embeds the query, queries the
    ElevenLabs index, formats `[source]: text[:500]` blocks;
    **all exceptions swallowed** (`except Exception: pass`).
  - L56–106 `generate_insights(df, auth_df=None)`: empty df → `[]`;
    computes total, escalation rate, avg response, RAG low-score
    (<0.4) subset, intent counts, classify avg, auth failure rate;
    builds a text metrics summary including up to 5 knowledge-gap
    query strings; fetches platform context for a fixed query.
  - L109–146: GPT-4o chat completion (temperature 0.3), system
    prompt demanding specific/actionable/platform-aware JSON array;
    strips markdown fences if present; `json.loads`; on any
    exception returns a single `{"type": "error", …}` insight
    containing `str(e)`.
- **Dependencies:** `pandas`, `openai`, `pinecone`, `dotenv`;
  env `PINECONE_API_KEY`, `PINECONE_ELEVENLABS_INDEX`,
  `OPENAI_API_KEY` (implicit via `OpenAI()`). Fresh clients are
  constructed per call (L34–35, L110).
- **Side effects:** paid OpenAI embedding + GPT-4o calls and a
  Pinecone query per invocation; sends metric summaries and raw
  low-score `rag_query` texts to OpenAI.
- **Risks / bugs / dead code:**
  - **[BUG] Crash when classify timing is absent:** `classify_avg`
    is `None` when the column is missing/all-null (L79), but the
    summary f-string formats it as `{classify_avg:.0f}` (L94) —
    `TypeError` raised **before** the `try` block (L109), so it
    propagates and crashes the AI Insights page instead of
    returning the error insight. This is precisely the
    old-schema case the dashboard elsewhere guards against.
  - **[BUG] Unguarded column assumptions:** `df["intent"]`,
    `df["response_time_ms"]`, `df["rag_query"]`, `df["rag_score"]`
    (L66–76) raise `KeyError` on schema drift, also outside the
    `try`. `auth_df["result"]` (L85) likewise.
  - **[SMELL] Auth failure rate denominator** includes handoff
    `transferred` rows (L84–86: failures / all rows), disagreeing
    with `dashboard/app.py` (§1.6). With many handoffs the rate is
    diluted toward zero.
  - **[RISK] Citizen query text leaves the system:** knowledge-gap
    `rag_query` strings (L100–101) are embedded in the GPT-4o
    prompt. Queries can contain names/refs spoken by citizens;
    there is no redaction. Same for the metrics summary generally.
  - **[SMELL] Fragile output contract:** fence-stripping (L140–141)
    assumes a newline after the opening fence; `json.loads`
    result is returned unchecked — if the model returns a JSON
    object instead of an array, `app.py` iterates its keys and
    `insight.get(...)` raises `AttributeError`. No schema
    validation of `type/priority/title/detail`.
  - **[SMELL] Error leakage + silent degradation:** exception text
    is shown to the dashboard user (L145–146), while Pinecone
    failures are silently swallowed (L50–51) so insights quietly
    lose platform context with no signal. No timeout or
    `max_tokens` on the GPT-4o call; model name `gpt-4o`
    hardcoded (cost/latency choice not configurable).
  - **[DEAD] `datetime` imported (L14), never used.**
    `auth_df: pd.DataFrame = None` (L56) is a wrong annotation
    (should be `| None`), cosmetic.

---

# Part 3 — `rag/`

## 3.1 `rag/__init__.py` (2 lines)

- **Purpose:** package marker; comments map chunker/embedder/
  retriever files.
- **Risks:** **[SMELL] incomplete map** — `embed_elevenlabs.py`
  (the second embedder) is not mentioned. Otherwise accurate.

## 3.2 `rag/chunker.py` (143 lines)

- **Purpose:** split knowledge-base markdown into embedding-ready
  chunks: by `##` headers first (semantic boundaries), then by
  size with overlap. Driven by `data/knowledge_base/manifest.json`.
- **Key logic:**
  - L20–26: `KB_DIR` = `<repo>/data/knowledge_base`,
    `MANIFEST_PATH`, constants `MAX_CHUNK_SIZE=800` chars,
    `CHUNK_OVERLAP=100`, `MIN_CHUNK_SIZE=50`.
  - L29–34 `Chunk` dataclass: `id`, `text`, `metadata`.
  - L37–40 `load_manifest`: `json.load` of the manifest (verified:
    40 docs, 20 en / 20 hi, categories appointments/civil_registry/
    drivers_license/general/passport ×8).
  - L43–58 `_split_by_headers`: new section at each `## ` line
    (header kept with its content); preamble before the first
    header (incl. `#` title) becomes its own section; empties
    dropped.
  - L61–82 `_split_by_size`: if ≤800 chars return as-is; else walk
    with 100-char overlap, preferring to break at the last `.` or
    newline inside the window.
  - L85–130 `chunk_document(doc_meta)`: resolves `KB_DIR /
    doc_meta["path"]`, warns + returns `[]` if missing, reads
    UTF-8, splits, drops sections/sub-chunks <50 chars, emits
    `Chunk(id="{doc_id}_chunk_{section}_{sub}", metadata={doc_id,
    category, language, doc_type, title, chunk_index=section})`.
  - L133–143 `chunk_all_documents`: manifest → all chunks, logs
    counts.
- **Dependencies:** stdlib + `agent.logging_config`; the manifest
  and markdown files under `data/knowledge_base/` (outside scope,
  verified present).
- **Side effects:** file reads + logging only. Deterministic ids
  make re-embedding idempotent at the Pinecone upsert level.
- **Risks / bugs / dead code:**
  - **[BUG, latent] `_split_by_size` can loop forever:** after a
    sentence-boundary break, `start = end - overlap` (L80). If the
    only `.`/`\n` in the window sits just after `start` (e.g.
    break at `start+2`), the next `start` moves **backwards** and
    the same break is found again — infinite loop. Real KB text
    (dense sentences) makes this unlikely, but a document with a
    long unpunctuated stretch after an early period triggers it.
    A `start = max(start + 1, end - overlap)` guard fixes it.
  - **[SMELL] Short content is silently lost:** sections and
    sub-chunks under 50 chars are dropped (L107–115) — a short but
    complete answer (e.g. a fee line under its own header) never
    reaches the index, with no log.
  - **[SMELL] `chunk_index` is the section index** (L126), repeated
    across sub-chunks of one section and skipping dropped
    sections — it does not order chunks within a document.
    Metadata carries no source path, so a retrieved chunk cannot
    be traced to its file beyond `doc_id`.
  - **[SMELL] Header model is shallow:** only `## ` splits; `###`
    subsections stay glued to their parent, and a `#` title +
    intro becomes a chunk of its own if ≥50 chars (often
    low-value retrieval bait). Devanagari sentence punctuation
    (`।`) is not a break candidate in `_split_by_size`, so Hindi
    sections break at newlines/periods or mid-sentence at 800.
  - **[SMELL] Manifest trust:** `doc_meta["path"/"id"/"category"/
    "language"/"doc_type"]` are indexed without validation
    (KeyError aborts the whole run, L92/L116–124), and `path` is
    joined without sanitisation (`../` would escape `KB_DIR`).
    Acceptable for a repo-owned manifest; brittle as a pipeline.

## 3.3 `rag/embed.py` (189 lines)

- **Purpose:** offline indexing CLI for the citizen KB:
  chunk → OpenAI `text-embedding-3-small` (1536-d) → Pinecone
  serverless index (cosine, aws/us-east-1). Flags `--reset`,
  `--validate`, `--validate-only`.
- **Key logic:**
  - L17–34: `load_dotenv()` at import; model/dimension constants;
    `INDEX_NAME` from `PINECONE_INDEX_NAME` (default
    `gov-citizen-services`); batch size 50.
  - L37–47 client factories: Pinecone key checked with a clear
    `ValueError`; OpenAI client unchecked (`OpenAI()` raises its
    own error if `OPENAI_API_KEY` is missing).
  - L50–73 `ensure_index`: list indexes; on reset delete + sleep
    5 s; create if absent; poll `describe_index(...).status.ready`
    every 2 s until ready.
  - L76–98 `embed_chunks`: batches of 50 texts per embeddings
    call; zips chunks with `response.data`; metadata = chunk
    metadata + full `text` (so retrieval needs no second store).
  - L101–112 `upsert_vectors`: batched upsert, logs total count.
  - L115–150 `validate`: five fixed queries (3 Hindi, 2 English)
    with expected categories; prints PASS/WARN/FAIL by top-1
    category. Expected `drivers_license` (L122) matches the
    manifest category — note this differs from the services
    catalog id `driver_license` (§1.5), a naming split across the
    codebase.
  - L153–189 `run()` pipeline + argparse.
- **Dependencies:** `openai`, `pinecone`, `dotenv`,
  `rag.chunker`, `agent.logging_config`; env `PINECONE_API_KEY`,
  `PINECONE_INDEX_NAME`, `OPENAI_API_KEY`; network + paid API.
- **Side effects:** creates/deletes a Pinecone index (`--reset`
  is destructive, no confirmation prompt), upserts vectors,
  spends OpenAI embedding tokens. Import loads `.env` and freezes
  `INDEX_NAME` from the environment at import time.
- **Risks / bugs / dead code:**
  - **[SMELL] No retry/backoff** despite the docstring's "Handles
    batching for API rate limits" (L5): a 429 from OpenAI or
    Pinecone aborts the run mid-pipeline, possibly after
    `--reset` already deleted the index — leaving retrieval with
    an empty/partial index until a successful re-run. Re-running
    is idempotent (deterministic ids), which is the saving grace.
  - **[SMELL] Stale vectors are never removed:** upsert overwrites
    same-id chunks, but if a document shrinks or is removed from
    the manifest, its old chunk ids remain in the index and keep
    being retrieved. Only `--reset` (full delete) cleans up.
  - **[BUG, latent] `zip(batch, response.data)` (L89)** silently
    truncates if the API returns fewer embeddings than inputs,
    and ignores `embedding_data.index` ordering. In practice the
    API returns one per input in order; the code would not notice
    if it didn't.
  - **[SMELL] Unbounded readiness poll** (L69–71): if index
    creation stalls, the CLI hangs forever logging every 2 s; the
    fixed `sleep(5)` after delete (L57) can race a slow deletion
    and fail the recreate with "already exists".
  - **[SMELL] Validation output mangles Hindi:** results are
    ascii-encoded with `errors="replace"` (L148), so the Hindi
    test queries print as `?`s — the PASS/WARN signal survives,
    the query text does not. `--validate-only` does not ensure
    the index exists first (L158–161), so it fails with a raw
    Pinecone error on a fresh account.
  - **[SMELL]** Chunk text duplicated into Pinecone metadata
    (L93) is the retrieval design (§3.5 depends on it); metadata
    size limits are not a concern at 800 chars, but every
    re-embed rewrites full text.

## 3.4 `rag/embed_elevenlabs.py` (179 lines)

- **Purpose:** parallel indexing CLI for ElevenLabs platform docs
  into a separate Pinecone index (`PINECONE_ELEVENLABS_INDEX`,
  default `elevenlabs-docs`), consumed by `dashboard/insights.py`
  for platform-aware recommendations.
- **Key logic:**
  - L21–38: `load_dotenv()` at import; `DOCS_DIR =
    <repo>/elevenlabs_documentations`; same model/dims/batch and
    chunk constants as `chunker.py`, redeclared locally.
  - L41–45: its own `Chunk` dataclass (duplicate of
    `rag/chunker.py:29–34`).
  - L48–89 `_chunk_markdown`: regex split on `\n(?=##\s)`;
    sections <50 dropped; ≤800 kept whole; larger sections split
    by paragraphs with 100-char tail overlap; ids
    `el-{doc}-{section}[-{sub}]`; metadata only
    `{source, category: "elevenlabs_docs"}`.
  - L92–104 `chunk_all_docs`: globs `*.md` in `DOCS_DIR`, chunks
    each, logs totals.
  - L107–171 `run(reset, validate_after)`: inline copy of
    `embed.py`'s ensure-index/embed/upsert logic; optional
    validation with five English platform queries, top-2.
  - L174–179 argparse (`--reset`, `--validate`; no
    `--validate-only`).
- **Dependencies:** `openai`, `pinecone`, `dotenv`,
  `agent.logging_config`; env `PINECONE_API_KEY`,
  `PINECONE_ELEVENLABS_INDEX`, `OPENAI_API_KEY`; a docs directory
  that must exist on disk.
- **Side effects:** same class as `embed.py` — index create/delete,
  upserts, paid embeddings.
- **Risks / bugs / dead code:**
  - **[BUG] Source directory does not exist in this repo:**
    `elevenlabs_documentations/` is absent (verified), and nothing
    else references it. `chunk_all_docs` therefore globs zero
    files, `run()` embeds/upserts **zero vectors without error**,
    and `--validate` prints FAIL for every query. Worse, the
    failure is silent in normal mode: the dashboard insights
    engine then queries an empty/nonexistent index and degrades
    to context-free recommendations (§2.3). The pipeline looks
    runnable but has no input.
  - **[SMELL] Duplicated pipeline:** chunking constants, `Chunk`,
    ensure-index, embed, and upsert logic are copy-pasted from
    `chunker.py`/`embed.py` with small divergences (paragraph
    splitting vs sentence splitting; metadata without
    language/doc_type/title). Fixes (e.g. retry, stale-vector
    cleanup) must be made twice; the two chunkers already behave
    differently on the same markdown.
  - **[BUG, minor] Oversized single paragraphs pass through:** if
    one paragraph exceeds 800 chars, it becomes `current` whole
    (L80) and is emitted oversized (L82–87) — chunk size is a
    soft target here, unlike `chunker.py`'s hard-ish cap. The
    100-char overlap slice (L77) can also cut mid-word.
  - **[SMELL]** `chunk_all_docs` globs twice (L96, L103) just to
    count files; metadata lacks `language`, so this index can
    never serve `retriever.search`'s language filter — correct
    only because insights queries it unfiltered.
  - Same unbounded readiness poll / delete-race / no-retry issues
    as `embed.py` (L118–134, L141–153).

## 3.5 `rag/retriever.py` (159 lines)

- **Purpose:** query-time RAG — embed the question, search
  Pinecone with language (+optional category) filter, return
  scored chunks; format them for LLM prompts or for TTS.
  Used by agent nodes `faq_answer` and `status_check`
  (grep-verified, outside scope).
- **Key logic:**
  - L11–22: `load_dotenv()` at import; model + `INDEX_NAME` from
    `PINECONE_INDEX_NAME` (must match `embed.py`'s env/default —
    convention, not shared constant).
  - L25–32 `RetrievalResult`: text, category, doc_type, title,
    score.
  - L35–39 `_get_clients`: **new Pinecone + OpenAI clients on
    every call**; Pinecone key passed as
    `os.getenv("PINECONE_API_KEY")` with no presence check.
  - L42–99 `search(query, language="en", category=None, top_k=3)`:
    embeds query, builds filter `{language[, category]}`, queries
    with metadata, maps matches to `RetrievalResult` (text from
    metadata, defaulting `""`), logs query prefix + result count
    + top score.
  - L102–117 `format_context`: `[Source i: title (category)]`
    blocks for LLM grounding; `""` when empty.
  - L120–159 `format_context_tts`: strips markdown headers,
    bullets, numbered lists, measurements (`5x6 cm`), long
    parentheticals (>30 chars), collapses whitespace, joins
    results, truncates to first 3 sentences.
- **Dependencies:** `openai`, `pinecone`, `dotenv`,
  `agent.logging_config`; env `PINECONE_API_KEY`,
  `PINECONE_INDEX_NAME`, `OPENAI_API_KEY`; an index populated by
  `rag/embed.py` with `text` in metadata.
- **Side effects:** one paid embedding call + one Pinecone query
  per search; logs the first 50 chars of every query (L93–96) —
  citizen question text in logs.
- **Risks / bugs / dead code:**
  - **[RISK] No failure handling:** missing keys, OpenAI/Pinecone
    outages, or a missing index raise straight into the calling
    LangGraph node. There is no degraded "answer without RAG"
    path in this module; whether callers catch is outside scope,
    but the retriever itself offers no safety net — notable
    because voice latency/availability depends on it.
  - **[SMELL] No relevance threshold:** top-k results are returned
    however low their cosine score; an off-topic question still
    injects 3 chunks into the LLM context (`format_context`),
    inviting grounded-sounding irrelevance. The dashboard treats
    <0.4 as a knowledge gap (§2.2), but the retriever does not
    apply that line.
  - **[SMELL] Strict language filter, no fallback:** a Hindi query
    only matches Hindi chunks (L69). The KB is balanced 20/20
    today, but any topic documented in one language only is
    invisible to the other. Category filter values must match
    manifest spelling (`drivers_license`, not the catalog's
    `driver_license`) or results silently empty.
  - **[SMELL] Per-call client construction** (L59) adds connection
    setup to every voice turn; clients are cheap-ish but not free,
    and there is no caching/`lru_cache` as in the dashboard.
    `match.metadata` is assumed non-None (L85–88) — true for
    indexes built by `embed.py`, a crash otherwise.
  - **[BUG, minor] TTS formatter vs its docstring:** it claims to
    convert "digits to words for natural speech" (L125) — no such
    code exists; fees/dates are read as digits. Sentence
    truncation splits on `[.!?]` (L155), so abbreviations/decimals
    (`Rs. 1,500`, `Dr.`) create false sentence boundaries and can
    cut the answer early, while Hindi `।` is not a delimiter, so
    Hindi answers are never truncated to 3 sentences. Stripping
    parentheticals >30 chars (L144) and measurements (L142) can
    remove conditions citizens actually need (photo size is the
    classic example the regex targets).
  - **[SMELL]** `import re` inside the function (L131) on every
    call — harmless, but inconsistent with module style.

---

# Part 4 — Cross-cutting findings

1. **Authentication exists, authorisation does not.** `auth.py`
   verifies identity but issues no token/session credential;
   `services.py`, `twilio_webhook.py`, and the dashboard all trust
   bare sequential ids / phone numbers / URL knowledge. The
   security boundary is purely "who can reach the port" — true for
   a mock, and the single most important thing to change before
   any real citizen data touches this code. (§1.4–§1.7, §2.2)
2. **PII discipline is uneven.** Raw Aadhaar is never stored
   (good), last names are masked to initials in profiles (good),
   guest logs omit questions (good) — but the webhook logs DOB +
   last-4 (§1.4), Twilio logs full phone numbers (§1.7), the
   retriever logs query text (§3.5), insights sends citizen
   queries to OpenAI (§2.3), and the audit log stores the Aadhaar
   hash itself (§1.4). The stated policy ("No raw PII in logs")
   is not uniformly kept.
3. **Import-time side effects everywhere:** `api/models.py`
   (dotenv + engine), `rag/embed*.py` / `retriever.py` (dotenv +
   env-frozen index names), `dashboard/app.py` (engine + page
   config + CSS). Configuration is captured at first import;
   tests and CLIs must set env before importing, and the
   dashboard's missing `load_dotenv` (§2.2) is a direct
   consequence of this pattern being applied inconsistently.
4. **Duplication with drift:** `normalize_database_url` ×2,
   `hash_aadhaar` ×2, `Chunk` + chunk constants ×2, embed/upsert
   pipeline ×2, fee schedule ×3 (catalog, seed constant, seed
   notes), `driver_license` vs `drivers_license` naming. Each
   copy is currently consistent enough to work; none is protected
   against the next edit.
5. **Schema evolution by reader-side guards.** `create_all`
   never migrates (§1.3); the dashboard checks for optional
   columns (§2.2) while other readers (`page_logs`, `insights.py`)
   assume them and crash (§2.2–§2.3). One migration mechanism
   (even a hand-rolled `ALTER TABLE … ADD COLUMN IF NOT EXISTS`
   in `init_db`) would retire a class of bugs.
6. **Mock elements that look real:** handoff `transferred=True`
   + queue position 3 (§1.6), webhook auth that only recognises
   seed citizens (§1.4), ElevenLabs-docs index with no source
   documents (§3.4), dashboard resolution rate (§2.2). Each is
   defensible in a demo; each will mislead the first person who
   trusts the output without reading the code — this document is
   partly a map of those spots.
7. **Dead code inventory:** `mask_aadhaar` import (`auth.py:22`),
   `datetime/timezone` import (`services.py:14`), `latest_app`
   query (`twilio_webhook.py:59–64`), `FEE_SCHEDULE_INR` +
   `Base`/`engine` imports (`seed_data.py:18,39–44`), `datetime`
   import (`insights.py:14`), stale comments
   (`dashboard/__init__.py`, `rag/__init__.py`, `handoff.py:5`,
   `app.py:4–12`). Small, but together they signal where the code
   and its documentation have drifted apart.
8. **What is genuinely solid:** deterministic chunk ids +
   idempotent upserts; generic-401 webhook failures; audit
   logging on the two main auth paths; FK-safe seed reset order
   with analytics preservation; slot generation honouring office
   hours/weekends/booked set; dashboard column guards on the
   Node Details page; honest "Mock government backend" labelling
   in `api/server.py`. The bones are demo-appropriate; the gaps
   above are the distance to production.


---

# Part: Tests, data, docs, frontend

# SevaSarthi analysis — tests, knowledge base, docs, frontend

Scope read line by line: `tests/` (all files), `data/knowledge_base/` (all 40 Markdown files + `manifest.json`; every category/language sampled in §3.3 and every file listed in §3.4), `docs/` (all existing files), `frontend/index.html`, `frontend-app/src/` and `frontend-app` configs. `node_modules/`, `dist/` bundles and `package-lock.json` internals were inventoried, not line-read. No existing file was edited; no test suite was run (read-only brief), so "broken" below means broken by internal contradiction, vacuous assertion, or a claim another in-scope file refutes — not a fresh run result.

Snapshot warning: at analysis time (26 Dec 2026 evening IST) `frontend/`, `frontend-app/` and 11 `docs/*.md` files were **untracked** in git, and `frontend-app/test-results/` (Playwright traces, `.last-run.json` = `failed`, 4 failed test ids) existed at first listing and was **deleted during this analysis** by parallel work. Treat every status claim in the untracked docs as a moving local draft, not repo truth.

## 0. Headline findings

1. **The auth test suite contradicts the Aadhaar suite.** Seed citizen Arun's number `123456789012` (`tests/conftest.py:43`, `tests/test_auth.py:23`) is the exact placeholder `tests/test_aadhaar.py:53-56` requires `validate_aadhaar` to reject, yet `tests/test_auth.py:32-42` expects auth with it to succeed — and to report `application_status == "in_review"` although Arun's seeded applications are `additional_docs_needed` + `approved` (`tests/conftest.py:69-74`). At least one side is wrong; nothing in-scope reconciles them.
2. **Turkish-origin leftovers survive in tests** (not in the knowledge base): `Kadikoy/Uskudar Office`, passport fee in "lira" (`tests/test_core_system.py:203,334-336,374,381,461,739,825,1144`), Turkish assertion fallbacks `Soyad`/`bulunamadi`/`ucret`/`Sistem`/`anlayamadim` (`tests/test_auth.py:127,147`, `tests/test_handoff.py:98,114`, `tests/test_edge_cases.py:129`), and a Turkish test citizen "Ayse Celik" (`tests/voice_e2e_test_roadmap.md:15,131`). These assertions pass even if the product still answers in Turkish — they mask regressions instead of catching them.
3. **Knowledge-base fees and procedures carry no sources.** No file cites an official page for any fee; only appointments/passport link portals at all. Several claims look invented or carried over (passport collection by proxy, Eid = 3/4 office-closure days, no-show booking bans, fake `1800-xxx-xxxx` helpline and `support@sevasarthi.gov.in`). Detail in §3.2. `docs/BUG_REGISTER.md:8` and `docs/PROJECT_AUTOPSY.md:21` admit the official-source audit is still pending — so the KB must not be quoted to citizens as verified.
4. **Working-hours truth is four different values**: KB 10:00–17:00 (`data/knowledge_base/appointments/en/working_hours.md:9-13`), seeded offices 09:00–17:00 / 08:00–16:00 (`tests/conftest.py:137-144`), guest-info test expects `09:00` (`tests/test_handoff.py:81,90`), voice roadmap and core mock say 8AM–5PM (`tests/voice_e2e_test_roadmap.md:25`, `tests/test_core_system.py:733`). A citizen can be told any of these depending on path.
5. **Docs overclaim vs the untracked status docs.** Tracked `docs/application_summary.md` claims "<3 seconds", "no hallucination", 231 tests, EN/TR switching (`:37,41,52`); untracked `docs/FINAL_JURY_REPORT.md:62` scores 68/100 and `docs/TEST_RESULTS.md:7,18` says pytest/Playwright were not run — while a Playwright `test-results/` with 4 failures briefly existed. The tracked marketing docs and the local status docs describe different projects.
6. **Two citizen frontends, already drifting.** `frontend/index.html` (static fallback) still deletes the conversation on language change (`:103`), re-announces streaming text to screen readers (`:58,95`), and has no timeout/retry/offline handling — all fixed in `frontend-app/`. `docs/DECISION_LOG.md:6` keeps both; every future fix must be made twice or the fallback silently rots.
7. **Test isolation is fictional.** `tests/conftest.py:6-8` promises per-test transaction rollback; the code only wipes `AuthAuditLog` (`:154-163`). Mutations persist across the session, so e.g. `tests/test_services.py:215-225` deleting citizen 2 (Priya) breaks Priya-dependent auth tests if ordering changes, and appointment/duplicate tests are order-coupled.

## 1. tests/ — per file

Counts: 11 `test_*.py` files, 229 test functions; with parametrization (`test_intent_detection` 1→11 scenarios, `test_language_detection` 1→5) that is 243 collected cases before skips. Live-dependency skips: OpenAI key gates intent classification, FAQ, full-graph and parts of escalate/SSE in `test_core_system.py` (9 `skipif`), ElevenLabs key gates `test_agent_connection.py:69-72`, `test_intent_detection.py:85-88`, `test_language_detection.py:57-60`. An offline run therefore proves much less than the file names suggest.

### tests/__init__.py (2 lines)
Purpose: package marker + author line. No risk.

### tests/eval/__init__.py (3 lines)
Purpose: placeholder for an "automated conversation evaluation framework — implementation in ISSUE-23" (LLM-as-judge, scorecards). Dead: no code, no other in-scope reference to ISSUE-23; a promise, not a framework. Risk: readers assume eval coverage exists.

### tests/conftest.py (174 lines)
Purpose: shared in-memory SQLite (`StaticPool`, `:31-37`), session-scoped seed of 23 citizens / 9 applications / 4 offices (`:42-145`), audit-log wipe per test (`:154-163`), FastAPI `get_db` override installed at import (`:166-174`).
Risks/broken:
- Docstring rollback promise is false (finding 7); only the audit log is cleaned. Appointments/documents/deletions leak between tests.
- Unused imports `hashlib` (`:13`) and `generate_valid_aadhaar` (`:23-25`) — the valid-Aadhaar generator exists but seed numbers are hand-typed, several starting with 1/3/4/6/7/8/9 and including the banned placeholder (finding 1). The `try/except ImportError` fallback to `generate_valid_tc`/`hash_tc` (`:22-25`) is a Turkish-era rename shim: if the import ever breaks, tests silently use the old names.
- `_city` is unpacked and discarded (`:108`): seed cities (New Delhi…Bengaluru) never reach the DB, so any city-based behaviour is untestable here, and the three foreign-named citizens (John Smith/Sarah Johnson/David Williams, `:63-65`) sit in Indian cities with a US phone (`+15551000021`).
- Seed applications are dated 2024-06…2025-03 (`:69-95`) — stale demo data; statuses/offices disagree with `test_auth.py:42` (finding 1) and with the 26-application/6-office live seed claimed in `docs/PROJECT_AUTOPSY.md:15`.
- Importing `api.server.app` and mutating `app.dependency_overrides` at module import (`:28,174`) is global and never restored; any non-test import of conftest hijacks the app DB.

### tests/test_aadhaar.py (135 lines, 23 tests)
Purpose: `validate_aadhaar` / `normalize_aadhaar_input` / `extract_partial_aadhaar` / `mask_aadhaar` unit tests.
Risks: docstring premise "no checksum algorithm" (`:4`) is wrong for real Aadhaar (Verhoeff check digit) and is repeated in `docs/auth_flow.md:99` — the suite enshrines format-only validation, so a mistyped-but-12-digit number passes. `VALID_AADHAAR = "234567890123"` (`:17`) is asserted valid without checksum proof. No tests for leading 0/1 (UIDAI numbers don't start with 0/1), non-string input, or Devanagari digits from Hindi STT. Mask keeps last 4 (`:130`), which conflicts with log masking keeping first 3 + last 4 (see test_logging).

### tests/test_agent_connection.py (89 lines, 9 tests)
Purpose: `AgentConfig.validate()` unit tests + one live ElevenLabs reachability test.
Risks/broken: docstring promises "agent responds to a basic greeting" (`:8`) — no such test exists. Live test (`:79-89`) only fetches the agent and prints its name; skipped unless `ELEVENLABS_API_KEY` is set, but not gated on agent id, so key-without-agent fails rather than skips. `test_default_language` (`:45-48`) asserts against the ambient env var, so it passes whatever the environment says. `test_custom_llm_url_defaults_empty` (`:63-66`) passes `clear=False` and an explicit `""`, proving nothing about defaults. Fake keys are literal strings in file (harmless, but pattern invites real ones).

### tests/test_auth.py (276 lines, 21 tests)
Purpose: `/auth/verify/aadhaar`, `/auth/verify/app-ref`, `/auth/verify/webhook`, progressive guidance, PII-in-response, audit log.
Risks/broken:
- Finding 1: valid-credentials tests (`:32-42,84-93`) use the banned placeholder number and expect `in_review`; as written they contradict conftest seed + aadhaar validator.
- Error-message assertions accept Turkish (`Soyad`, `bulunamadi`, `:127,147`) — regression-masking.
- Distinct errors for wrong-DOB (`:54-62`) vs not-found (`:64-72`) leak which factor failed (enumeration oracle); the suite locks that behaviour in instead of flagging it.
- Webhook test (`:155-163`) accepts `200 or 401` and only checks another citizen's number isn't echoed — it would pass if webhook auth were completely broken or always rejecting.
- No rate-limit/lockout test despite 3-attempt guidance (`:190-197` tests wording only, with a malformed number); no test that attempt counting is server-side rather than client-supplied `attempt_number`.
- Audit hash asserted only as 64 chars and ≠ raw (`:274-275`); unsalted SHA-256 of a 12-digit space is brute-forceable, unremarked here or in docs.

### tests/test_core_system.py (1,409 lines, 104 tests)
Purpose: LangGraph node endings (status/appointment/document/FAQ/complaint/escalate), routing, full-graph flows, SSE proxy, circuit breaker, utilities, state shape. The strongest file in the suite; also the most misleading.
Risks/broken:
- Header claims "Covers EVERY possible product ending… All tests use English" (`:6-7`): Hindi — the product's primary language per docs — is essentially untested except one escalate case (`:947-956`), and intent/FAQ/full-graph classes are skipped without a live OpenAI key (`:99,720,1015`), making them costly, nondeterministic LLM tests, not unit tests.
- Turkish fixtures: Kadikoy/Uskudar offices (`:203,334-336,374,381,461`), mocked RAG fee "two thousand five hundred lira" (`:739`) asserted acceptable (`:825`), "Passport fee is two thousand lira" (`:1144`). A fee answer in lira passes.
- Case bug: `test_edge_robot_question` lowercases the message then checks `"Praveen" in msg` (`:795-797`) — that branch can never be true.
- Fixture drift: `PROFILE_SINGLE_APP` is "John", ref `2024-EN-0001` (`:65-73`); `PROFILE_MULTI_APP` Arun has initial `Y***` (`:75-83`) though conftest Arun Sharma is `S***`. Mock dates are 2026-04/05 (`:334-336,460-461`) — past dates relative to Dec 2026, harmless only because APIs are mocked.
- Private-function monkeypatching throughout (`_fetch_all_applications`, `_book_via_api`, `_rag_lookup`, `_ENABLE_TRANSFER`, `_cb_failures`…): tests break on refactors and prove node wording, not integration. Several assertions are substring-or ("review" or "under review", `:211`) so wrong-but-similar text passes.
- Circuit-breaker/SSE fixtures mutate global server state (`:1177-1179,1286-1289`) and the health test leaves the breaker open (`:1338-1343`) with no teardown restore — order dependence for any later health test.
- `test_sse_stream_starts_with_role` (`:1266-1276`) is **not** key-gated and posts a real chat request; offline it depends on fallback behaviour the file never documents. `test_language_defaults_to_english` (`:1230-1236`) locks English as default, contradicting Hindi-first claims in `docs/test_report.md:15-16` and `test_agent_connection.py:45-48`.
- State test (`:1398-1409`) checks the test's own `make_state` helper contains fields it put there — circular; `Intent` import (`:1385`) is unused for validation, intents are a hand-copied list (`:1389-1393`).

### tests/test_edge_cases.py (139 lines, 24 tests)
Purpose: Aadhaar normalization/partial extraction variants + `normalize_date` formats incl. all 12 Hindi month names (`:131-139`).
Risks: largely duplicates `test_aadhaar.py` (same classes/methods) but uses the banned placeholder `123456789012` as the canonical valid number (`:25-52`) — direct contradiction of `test_aadhaar.py:53-56`. `test_hindi_month_lowercase` (`:102-104`) is byte-identical to `test_hindi_month_name` (`:98-100`) — Devanagari has no case; dead test. Turkish fallback `anlayamadim` (`:129`). No invalid-calendar dates (31 Feb), leap years, future DOB, or two-digit years.

### tests/test_handoff.py (122 lines, 10 tests)
Purpose: `POST /handoff` (transferred flag, queue position, audit row) and `POST /guest/info` (hours, fees, auth-required flag, fallback source).
Risks/broken: expects working hours `09:00` (`:81,90`) vs KB 10:00 (finding 4). Fee test accepts Turkish `ucret` (`:98`); fallback test accepts source `Sistem` (`:114`). No status-code assertions anywhere — a 500 with a JSON body containing the right substrings could pass several tests. Handoff always `transferred: true` with a queue position is asserted as correct (`:33-35`) though no operator system exists in scope — the suite certifies a fictional transfer.

### tests/test_intent_detection.py (144 lines, 11 live scenarios)
Purpose: ElevenLabs `simulate_conversation` + LLM-judge criteria for Hindi/English intents (status, booking, documents, fees, complaint, transfer, out-of-scope, legal guardrail, multi-intent).
Risks: live-only (key-gated, `:85-88`), paid, nondeterministic; top-level `elevenlabs` imports (`:17-22`) mean collection fails outright if the SDK is absent, skip or not. Vacuous pass: if `evaluation_criteria_results_list` is empty, the loop asserts nothing (`:138-144`). One scenario is internally inconsistent — `appointment_booking_hi` asks the civil-registry office for a driving-licence renewal (`:34`). `status_check_en` uses a "visa application" (`:64`), a service the product doesn't offer. Criteria are subjective judge prompts; no transcript assertions.

### tests/test_language_detection.py (115 lines, 5 live scenarios)
Purpose: same simulation harness for Hindi/English detection and mid-conversation switching.
Risks: same live/vacuous-pass structure (`:110-115`). English criteria explicitly excuse a Hindi first greeting (`:37`), so "responds in English" is only loosely enforced. No Hinglish (Roman Hindi) scenario — the likeliest real citizen input — and no mixed-script test. Duplicates the harness of `test_intent_detection.py` almost verbatim (maintenance ×2).

### tests/test_logging.py (83 lines, 10 tests)
Purpose: `PIIRedactionFilter` masking of Aadhaar/DOB; logger factory has filter.
Risks: masking keeps first 3 + last 4 digits (`123****9012`, `:31`) — more exposure than `mask_aadhaar`'s `****9012`, and DOB masking keeps the birth year (`:41`). Only `record.msg` strings are tested: no `args` interpolation, exception tracebacks, phone/OTP/email patterns, or Hindi-digit numbers. `test_multiple_pii_in_one_message` accepts two different outputs (`:66`) — loose. `logger.handlers[0]` (`:81`) assumes handler order/count.

### tests/test_schemas.py (34 lines, 3 tests)
Purpose: ElevenLabs system-tool registry: `language_detection` + `end_call` deployable, `transfer_to_number` registered but excluded "until Twilio configured" (`:21-22`).
Risks: asserts exact registry size 3 (`:26`) — brittle; no schema-shape validation of params beyond key presence (`:31-34`). Documents that human transfer by phone is not actually deployable, contradicting handoff/escalate promises elsewhere.

### tests/test_services.py (229 lines, 23 tests)
Purpose: applications lookup/list, appointment booking/list, document requests, services catalogue (5 services, bilingual names, auth flags), citizen deletion.
Risks/broken:
- Unauthenticated access is the tested contract: anyone who knows/guesses `citizen_id` lists applications (`:50-72`), books/cancels (`:86-157`), and `DELETE /citizens/2` succeeds with no auth (`:215-225`). The suite certifies an IDOR/erasure hole as expected behaviour.
- Deletion test destroys Priya for the rest of the session (finding 7).
- `request_ref.startswith("DOC-2026-")` (`:171`) hard-codes the year — breaks in 2027 if the backend uses the current year, or certifies a hard-coded year if it doesn't.
- Header claims "LangGraph node integration… nodes calling real API" (`:2-5`); the file contains no LangGraph imports at all — pure TestClient. Stale docstring.
- No validation tests: invalid service_type/document_type, malformed dates, oversized payloads, or appointment time/office choice (booking API takes only date, `:89-93`).

### tests/voice_e2e_test_roadmap.md (512 lines, 39 manual scenarios)
Purpose: manual live-voice checklist, flows A–N, results table (`:468-512`, all blank).
Risks/broken: prerequisites assume ngrok + ElevenLabs dashboard + `api.seed_data --reset` (`:7-10`) — none verifiable in scope. Test citizens disagree with conftest: Rajesh Sharma/John Fernandes/Ayse Celik/Arjun Joshi (`:13-16`) vs Arun/Priya/…; B1 credentials (last4 `0146`, father `M`, `:71-75`) match no conftest citizen, and C1 says Rajesh's passport is `in_review` (`:116`) while `:13` says additional-documents — internal contradiction. Working hours 8AM–5PM (`:25`, finding 4). Language flow K tests English only (`:360-367`) for a Hindi-first product. Blank results table = no recorded evidence this was ever run; `docs/application_summary.md:41` still counts it as coverage.


## 2. Cross-cutting test gaps

- No tests for: rate limiting, CORS, security headers, prompt injection through chat, KB/manifest integrity (nothing checks manifest ↔ files ↔ fees parity — this analysis did it by hand, §3.1), dashboard, RAG chunking/retrieval quality, or the citizen frontend in `tests/` (frontend tests live in `frontend-app`, §5).
- Assertion style is substring-or throughout; several tests accept Turkish, lira, fictional transfers and unauthenticated deletion as passing. Green here does not mean correct, safe, or India-first.
- Live tests (OpenAI/ElevenLabs) are the only coverage for intent, FAQ grounding, language switching and full-graph flows — exactly the product's core claims — and they are skipped in any keyless CI.

## 3. data/knowledge_base/

### 3.1 Structure and manifest

40 Markdown files = 5 categories × 2 languages (en/hi) × 4 doc types each: appointments (cancel_change, how_to_book, office_info, working_hours), passport / civil_registry / drivers_license (application_process, faq, fees, required_documents), general (appeal_rights, complaint_process, contact, data_protection). Every file has an `Author: Praveen Kumar Jayswal` line at line 3. Sizes are very uneven: appointments ~360–440 words/file, passport ~180–330, civil_registry 83–342, drivers_license 48–130, general 46–75 — the "general" rights/complaint/privacy content a citizen most needs in a dispute is the thinnest.

`manifest.json` (362 lines): 40 entries, each exactly `{id, path, category, category_label, language, doc_type, title}`. Verified by script: no duplicate ids/paths, every manifest path exists, every file is listed. Gaps: **no source URL, no last-verified date, no version/checksum, no jurisdiction (state), no chunk count** — nothing to audit fees against or to detect stale content. `category_label` is English even for Hindi entries. File naming is inconsistent: en files are prefixed in civil_registry/drivers_license/general (`civil_registry_fees.md`, `general_contact.md`) but not in appointments/passport, and hi files are never prefixed — any loader assuming a pattern will miss files; only the manifest is reliable. Numeric tokens match between en/hi pairs (script-checked; sole diff is `18,` vs `18` punctuation), so Hindi fees/times are faithful copies of the English claims — including the wrong ones.

Only 12 of 40 files contain any URL (appointments en/hi, passport en/hi); civil_registry, drivers_license and general cite no source at all, not even parivahan.gov.in as a link (it appears as bare text, `drivers_license/en/driver_license_application_process.md:21`).

### 3.2 Unverified fees and source claims (do not quote to citizens)

All fees are labelled "2026" / "indicative" with no official citation, effective date, or state scope:

| Claim | Where | Problem |
|---|---|---|
| Passport 36p ₹1,500 / 60p ₹2,000 / minor ₹1,000 / minor 60p ₹1,500 / Tatkal +₹2,000 | `passport/en/fees.md:9-16`, repeated `passport/en/faq.md:33`, hi mirrors | No source; "minor 60 pages" and senior/disability "reduced rates" (`fees.md:26-27`) unverified; cash/bank-transfer/instalment payment (`:19-22`) unverified |
| Driving licence ₹150–300 / ₹500–1,000 / test ₹300 / renewal ₹200–500 / duplicate ₹200–400 / IDP ₹1,000 | `drivers_license/en/driver_license_fees.md:7-14` | Ranges with no state or rule citation; "indicative 2026" only |
| Birth/death ₹0–50, late birth ₹500–1,000, marriage ₹100–500, residence ₹50, correction ₹100–200 | `civil_registry/en/civil_registry_fees.md:7-16`, ₹50 repeated `civil_registry_application_process.md:31` | State-varying in reality; presented as one schedule |
| First appeal usually free | `general/en/general_appeal_rights.md:9` | Which scheme/authority unspecified |

Procedure claims that are unverified and several likely wrong for India:
- Passport "collected from the PSK… collection by proxy with notarized power of attorney", mail delivery denied (`passport/en/application_process.md:38-41`, `faq.md:27-28`) — contradicts the normal Speed Post dispatch model; high citizen-harm if believed.
- Passport: walk-ins never accepted, appointment in 3–5 days, standard 5–10 / Tatkal 1–3 business days (`application_process.md:10-11,34-35`); renewal only within 6 months of expiry, both parents must attend for minors, name change needs court order (`faq.md:11,14,20`); 2 biometric photos 51×51mm (`required_documents.md:7`). None sourced.
- Appointments: no-show = 30-day booking ban, third no-show = 90 days + manager notification, max 2 reschedules/month, one-click SMS/email cancel link, real-time slot release (`appointments/en/cancel_change.md:9,42-45,52-55`); "most services require prior appointment", UMANG Aadhaar login, helpline lunch-hour tip (`how_to_book.md:7,14,33`). No source for any of it; the ban policy reads invented/carried-over.
- Working hours/holidays: Sat 10–13 "some offices", lunch closure 13–14 with auto-shifted slots, Eid al-Fitr 3 days / Eid al-Adha 4 days closure, eve-of-holiday 13:00 close, peak/quiet wait-time claims (`working_hours.md:14,23-24,37-38,48-54,68`) — Eid durations especially look like a non-India carryover; conflicts with test/seed hours (finding 4).
- Office info: four generic "Government Service Centre (PSK/ASK)" entries with no address, no phone ("check website"), identical service lists claiming residence/birth/death/family records at PSK/ASK, disabled access "Yes" for all (`office_info.md:11-58`). Useless for actually reaching an office; service claims unverified.
- Civil registry: hospital birth certificate same day + DigiLocker download, home birth within 30 days (FAQ says 21 — `civil_registry_application_process.md:8-16` vs `civil_registry_faq.md:6`), residence certificate by searching DigiLocker "issued documents" or in 10–15 minutes in person (`:22-31`), registrar "officiates" marriage with 2 witnesses and 3–5-day approval, no mention of notice period (`:37-49`).
- Driving licence: learner valid 6 months, permanent after 30 days, fail → reapply after 7 days, age 16 gearless with consent (no engine-capacity limit), medical certificate "40+ / transport" (`driver_license_application_process.md:6-16`, `driver_license_faq.md:6-15`, `driver_license_required_documents.md:9`).
- General: appeal in 30 days, second appeal to "higher authority / Information Commission" (conflates service appeals with RTI), complaint resolution "typically 30 days", DPDP summary with erasure/breach-notification promises (`general_appeal_rights.md:5-9`, `general_complaint_process.md:5-9`, `general_data_protection.md:5-11`). No statute section, authority name, or link.
- Contact placeholders presented as facts: `1800-xxx-xxxx`, `support@sevasarthi.gov.in`, `sevasarthi.gov.in` (`general/en/general_contact.md:7-9`, hi mirror; helpline also `civil_registry_application_process.md:60`, `driver_license_application_process.md:24`). A `.gov.in` identity the demo does not own — citizen-trust and impersonation risk if the RAG answers with it.

### 3.3 Sample of each category × language

- appointments/en `how_to_book.md`: UMANG/india.gov.in links, OTP login, channel table incl. land registry/ESIC/tax (`:47-53`) — services beyond the product's 4, inviting out-of-scope answers.
- appointments/hi `how_to_book.md`: faithful translation, same claims; "स्मार्टफोन पर SMS" (`:17`) mistranslates plain SMS confirmation.
- passport/en `fees.md` / passport/hi `fees.md`: identical numbers; hi adds "(किस्त/एफ़ड़ विकल्प उपलब्ध हो तो)" (`:22`) — garbled instalment wording, still unsourced.
- civil_registry/en `civil_registry_fees.md` / hi `fees.md`: identical table; only file pair with an explicit "indicative, confirm locally" note (`:16`) — the model the other fee files lack.
- drivers_license/en `driver_license_application_process.md` / hi `application_process.md`: terse 24-line process; placeholder helpline in both (`:24`).
- general/en `general_contact.md` / hi `contact.md`: placeholder helpline + invented gov.in email/portal in both languages (`:7-9`).

### 3.4 Per-file purpose (all 40)

Appointments (en+hi pairs): `cancel_change` — cancel/reschedule rules + invented no-show policy; `how_to_book` — portal/phone/app booking channels; `office_info` — 4 generic centres, no addresses; `working_hours` — schedule, holidays, peak times. Passport: `application_process` — 5-step PSK process + collection claim; `faq` — expiry/renewal/minor/lost/name-change; `fees` — table above; `required_documents` — new/renewal/lost document lists. Civil registry: `application_process` — birth/residence/marriage; `faq` — 5 Q&As; `fees` — table above; `required_documents` — birth/marriage/death lists. Drivers licence: `application_process` — learner→permanent→renewal; `faq` — age/download/fail/Aadhaar; `fees` — table above; `required_documents` — 7-item list. General: `appeal_rights`, `complaint_process`, `contact`, `data_protection` — 9–12-line summaries. Hindi files mirror English structure line-for-line (same line counts except passport process 40 vs 41); translation quality is generally clean Devanagari, so risk is content truth, not language.

## 4. docs/ — per file

Tracked (in git): `.gitkeep`, `ARCHITECTURE.md`, `DECISIONS.md`, `application_summary.md`, `auth_flow.md`, `conversation_flow.md`, `langgraph_value.md`, `lessons_learned.md`, `test_report.md`. Untracked local drafts: `API_CONTRACTS.md`, `BUG_REGISTER.md`, `DECISION_LOG.md`, `DESIGN_PROMPTS.md`, `FINAL_JURY_REPORT.md`, `INTEGRATION_MAP.md`, `MILESTONE_TRACKER.md`, `PROJECT_AUTOPSY.md`, `PROJECT_ROADMAP.md`, `RISK_REGISTER.md`, `TEST_RESULTS.md`.

- `docs/.gitkeep` — empty placeholder; dead now that docs exist.
- `docs/API_CONTRACTS.md` (9 lines, untracked) — citizen page, `/health`, chat SSE contract with limits (1–40 msgs, 4000 chars, 20/min/IP), demo-API list with honest "not official government integrations" (`:9`). Risk: contract asserted without tests in scope; `/health` fields and error codes unverified here.
- `docs/ARCHITECTURE.md` (304 lines) — mermaid system/sequence/workflow/node/analytics/ER diagrams. Stale: "FastAPI + SQLite" (`:9,47,83`) vs shared PostgreSQL in untracked docs; Collect Identity "GPT-4o-mini" (`:89,156,161`) vs `DECISIONS.md:25-27` GPT-4o everywhere; nodes call DB "via httpx" (`:61`) — httpx to a database is nonsense; example citizen/last4 (`0018`, Arun, `Mr. Sharma`, `:91-122`) matches no seed; ER schema omits Office, dates, audit citizen hash (`:237-304`). No citizen frontend, rate guard, or browser voice — pre-dates them, unmarked.
- `docs/BUG_REGISTER.md` (16 lines, untracked) — 13 bugs with severity/status; refreshingly honest (voice/RAG unproven, KB audit pending). Stale already: BUG-13 "Playwright… not run" (`:16`) vs the transient failed `test-results/`; "FIXED locally" claims (BUG-08…12) have no evidence links; BUG-05 assigns KB audit to a named person/date unverifiable in repo.
- `docs/DECISIONS.md` (116 lines) — 13 architecture decisions (ElevenLabs auth, stateless, GPT-4o, last-4 auth, SSE sentences, circuit breaker…). Risks: cost/quality claims unbenchmarked (`:34-36`); "equivalent security" for last4+DOB+initial (`:50`) overstates; duplicates/conflicts with untracked `DECISION_LOG.md` (two decision records, no precedence stated).
- `docs/DECISION_LOG.md` (8 lines, untracked) — 26 Dec decisions: same-origin page, browser speech first, 20/min guard, frontend v2 stack, CORS env origins, `VITE_API_BASE_URL`. Clear and current; risk is only that it is untracked and overlaps `DECISIONS.md`.
- `docs/DESIGN_PROMPTS.md` (123 lines, untracked) — Stitch/Figma/v0 prompt pack with good guardrails (no invented fees/data, no Aadhaar fields, reject fake official wording, `:116-123`). Risk: prompts embed exact disclaimer/greeting strings that will drift from `frontend-app/src/i18n.ts`; named fonts Hind/Poppins are not loaded by the app (§5).
- `docs/FINAL_JURY_REPORT.md` (80 lines, untracked) — two-cycle scored review 59→68/100 with evidence rules (`:4-7`). Honest about blockers; scores are judgement, not measurement; cycle-1 table already historical. "FINAL" in the name while `:79-80` says the loop continues.
- `docs/INTEGRATION_MAP.md` (2 lines, untracked) — one-paragraph data-flow map. Accurate at headline level; too thin to integrate from (no endpoints, env vars, or failure modes).
- `docs/MILESTONE_TRACKER.md` (10 lines, untracked) — owners/deadlines to 17 Jan 2027 EY submission. People/dates unverifiable from repo; statuses (TESTING/IN PROGRESS) have no evidence links.
- `docs/PROJECT_AUTOPSY.md` (34 lines, untracked) — reality/evidence table; the most honest status doc (KB unverified, license missing, voice/RAG blocked). Claims "verified earlier" live checks (`:5,13-15`) that cannot be re-verified from the repo; citizen page described as static-only (`:17`), already superseded by frontend-app.
- `docs/PROJECT_ROADMAP.md` (2 lines, untracked) — date list duplicating MILESTONE_TRACKER; one of the two will go stale first.
- `docs/RISK_REGISTER.md` (11 lines, untracked) — 8 risks/mitigations; sound list, no owner/date/residual-risk column.
- `docs/TEST_RESULTS.md` (27 lines, untracked) — layered run log. Internally stale: `:18` Playwright/pytest not run, `:22` vitest 10/10 (matches `sse.test.ts`), build sizes (`:13,21`) no longer match current `dist/` (JS 165,145 B, CSS 9,880 B at analysis). Static/grep "PASS" claims (`:4,16`) are inspection, not execution — labelled as such, to its credit.
- `docs/application_summary.md` (99 lines) — executive/marketing summary. Highest overclaim density: autonomous resolution "24/7, zero wait" (`:12`), "no hallucination" (`:22`), latency "<3s" (`:37`), "219 chunks" (`:40`, unverifiable in scope), "231 automated tests" (`:41` vs 229 functions/243 parametrized, many skipped), "EN/TR switching" (`:52` — Turkish leftover), ElevenLabs certifications/MoU/Gartner $80B/ROI $2.45M–$21M (`:46,57,81-92`) unsourced in-file, rate limit 60/min (`:68`) vs 20/min in API_CONTRACTS, "GDPR Article 17" (`:69`) for an India/DPDP product, GitHub link `github.com/Automaticare` (`:99`). Do not send externally without a truth pass.
- `docs/auth_flow.md` (231 lines) — deterministic workflow auth design, DPDP consent text, retry guidance. Contradictions: Method A is full 12-digit Aadhaar (`:90-100`, collection script asks full number `:114-118`) vs DECISIONS last-4-only and `:185,228` "never ask full"; "no checksum" (`:99`, see test_aadhaar); retention table claims DOB/last-name hashed, 30-day retention (`:149-154`) vs conftest plain-text DOB/father_name and no retention code in scope; masked format `1234****9012` (`:149`) matches neither mask implementation; audit JSON example fields (`:160-171`) don't match test-asserted audit columns.
- `docs/conversation_flow.md` (207 lines) — state diagram, intent/auth/out-of-scope/language design. Stale: tool names (`check_application_status`, `transfer_to_human`, `:79-85`) match no node/test names; language diagram shows only an EN preset, agent named "Praveen", "adding Arabic later" (`:142-178`) — pre-India-first leftovers; blank auth bullet (`:98`); widget-vs-telephony claims (`:180-189`) unverified.
- `docs/langgraph_value.md` (87 lines) — 12 LangGraph-vs-native capabilities with manual test scenarios. Aspirational where Pinecone is absent (BUG-03): RAG chaining/source attribution (`:6,38-41`) cannot currently run; seed names Rajesh/Arjun (`:10,17`) vs conftest Arun/Priya; "no hallucination" (`:39`) unproven.
- `docs/lessons_learned.md` (87 lines) — genuinely useful ElevenLabs/Custom-LLM failure log (workflow transitions, tool-call-only loops, deploy overwriting dashboard). Risks: "Oscar's Auth Principle" quote unattributed (`:45-48`); references `last_system_prompt.txt`, `agent.deploy` behaviour (`:19,43`) unverifiable in scope; open questions (`:50-53`) may be resolved by session-2 findings below them — no closure markers.
- `docs/test_report.md` (44 lines) — honest post-restore report: old pass claims removed, compile-check only (`:5-20`). Best-practice example in this repo. Minor: "see commit notes" for suite result (`:18`) is a dead pointer in-scope; "offline tests cover… language handling" (`:28-30`) is wrong — language tests are live ElevenLabs.


## 5. Frontend

### 5.1 frontend/index.html (122 lines, static fallback)

Purpose: single-file citizen chat (inline CSS/JS), demo disclaimer (`:40`), en/hi select, voice-reply toggle, 5 shortcuts, Web Speech in/out, SSE parsing against same-origin `/v1/chat/completions` (`:88`). Text is inserted via `textContent` (`:75,95`) — XSS-safe by construction. No external requests except the chat POST.

Risks/broken/dead:
- Language change calls `greet()` which wipes chat + history (`:76,103`) — the exact bug `docs/BUG_REGISTER.md:14` says was fixed in frontend-app; the fallback still has it. Toolbar/shortcut/notice/button labels never translate (only placeholder + status strings, `:73-74,103`); `lang` attribute updates but visible UI stays English.
- `aria-live="polite"` on the whole chat (`:58`) + per-delta `bubble.textContent` updates (`:95`) re-announce the streaming answer repeatedly to screen readers.
- No timeout, abort/stop, retry, or offline state: a hung fetch leaves `busy=true` forever (`:84-98`); on error the user bubble stays but history is popped (`:97`), and an empty stream stores the error text as the assistant's history turn (`:96`).
- Enter sends without IME-composition check (`:101`); shortcuts aren't disabled while busy (guarded only inside `send`, `:81`); `scrollIntoView({behavior:'smooth'})` ignores `prefers-reduced-motion` despite the CSS block (`:34,75`).
- Speech: raw answer spoken whole incl. markdown/URLs (`:78`); recognition `start()` has no try/catch (`:117`), interim results overwrite anything typed (`:114`), `speechSynthesis?.cancel()` assumes the API exists in clear/stop handlers (`:104,107`).
- Emoji as icons (🔊/🎤, `:47,62`), no skip link, favicon, manifest, OG tags or `<noscript>`; buttons/select height from padding alone (`:18,32`) likely under the 48px design rule; conversation id from `Math.random` (`:72`); inline script/style means no CSP can be strict. Duplicates i18n strings, shortcuts and SSE logic from frontend-app — drift already visible.

### 5.2 frontend-app/src/ — per file

`src/main.tsx` (13 lines) — StrictMode root render, throws if `#root` missing. Clean.
`src/vite-env.d.ts` (9 lines) — types `VITE_API_BASE_URL` only; `VITE_DEV_BACKEND_URL` untyped (used via `loadEnv` in config, so harmless).
`src/sse.ts` (25 lines) — pure `parseSseLine`/`splitSseBuffer`; malformed/tool-call/non-string deltas → `''`. Solid; note it silently swallows server error payloads, so an error JSON stream looks like an empty answer upstream.
`src/sse.test.ts` (63 lines, 10 vitest cases) — SSE parsing, i18n key parity, 5 shortcuts, speech langs, demo-warning, `cleanForSpeech`. Name undersells scope (also tests i18n/speech). No tests for `api.ts` streaming/abort/timeout, `App.tsx` behaviour, or `speech.ts` voice selection — the risky code is untested at unit level.
`src/api.ts` (99 lines) — `streamChat`: POST history slice(-20), `elevenlabs_extra_body{language,conversation_id}`, 60s timeout combined via `AbortSignal.any`, 429→`RateLimitError`, delta streaming. Risks: where `AbortSignal.any` is unavailable the timeout is silently dropped (`:46-48`); timeout covers the whole stream, so a slow-but-alive answer dies at 60s; final `TextDecoder` flush missing, so a multi-byte Devanagari character split at EOF can be lost (`:86,97`); no content-type check; `API_BASE` strips only one trailing slash, no whitespace trim (`:25`); answer is `trim()`ed, losing intentional formatting edges (`:98`).
`src/speech.ts` (85 lines) — recognition ctor lookup, `cleanForSpeech` (strip URLs/markdown, sentence split incl. `।`), voice pick + async-voices wait, stop. Risks: sentence regex splits decimals/abbreviations; underscores stripped from reference numbers (`:41`); first voice matching language prefix may be wrong region; `voiceschanged` listener leaks when the 600ms timeout wins (`:68-76`, guarded by `done` but never removed); `speak()` returns true even if no voice ever speaks (`:80`); no utterance error/end handling.
`src/i18n.ts` (137 lines) — typed `UiStrings`, full en/hi parity (test-enforced), 5 shortcuts each, `SPEECH_LANG` en-IN/hi-IN. Risks: tagline stays Roman Hindi in both (`:44,90`); Hindi status strings use masculine verb forms for SevaSarthi (`सोच रहा है`, `सुन रहा हूँ`, `:110,118`) — decide the persona's grammar once; "Application status" shortcut (`:82,128`) invites an auth flow the demo page elsewhere warns citizens not to feed real identifiers into; "Documents" prompt names no service (`:84,130`), guaranteeing a clarifying round-trip.
`src/styles.css` (37 lines) — Tailwind directives, ivory/navy base, gold focus ring, reduced-motion. Risks: font stack names Hind/Noto Sans Devanagari/Poppins but nothing loads them (no `@font-face`/link anywhere) — rendering falls back to system fonts, so design-doc typography claims are unproven; gold focus outline on gold selected buttons is low-contrast.
`src/App.tsx` (442 lines) — the citizen chat: language toggle keeping conversation (`:95-102`), shortcuts with Lucide icons (`:20,330-346`), streaming bubbles, stop/retry/offline/timeout states, mic with editable transcript, voice reply, skip link, safe-area composer. Generally the best-engineered file in scope. Risks:
  - Defaults to English (`:37,40`) despite Hindi-first product claims; greeting bubble stays in the old language after switching (history excludes it, so backend context and visible chat diverge).
  - `aria-live="off"` on conversation (`:349`) + status-only announcements (`:425-427`): screen-reader users hear "Answer ready" but not the answer. Streaming re-announce was fixed by silencing, not by announcing the final text.
  - Reset/new-chat during a stream: abort fires, but the aborted `send` finally-block still runs `setBusy(false)` + focus and its catch sets status "Stopped" over the fresh chat (`:85-93,163-190`); language change mid-stream completes with old-language strings/speech (`t`/`lang` captured, `:104-192`).
  - Bubbles state grows unbounded (render slices last 100, `:353`); history capped 40 (`:135,160`) but API sends 20 (`api.ts:55`) — silent context loss on long chats; module-level `nextId` (`:28`) shared across remounts.
  - Mic transcript overwrites typed input (`:214-220`); stopping the mic manually still announces "Heard you" via `onend` (`:228-233`) even if nothing was heard; `toggleVoiceReply` calls `stopSpeaking()` inside a state updater (`:242-247`) — side effect in updater, double-invoked under StrictMode dev.
  - Scroll-to-end on every streamed delta (`:71-74`) fights a user reading earlier messages; shortcut icon array is index-coupled to i18n order (`:20,331-332`) — reordering strings silently mismatches icons; skip link targets `<main>`, not the composer (`:251,259`).

### 5.3 frontend-app configs and other files

- `index.html` (22 lines) — meta/OG/Twitter, favicon, manifest, noscript. No `og:image`/`og:url`; absolute `/favicon.svg`, `/manifest.webmanifest`, `/assets/…` paths break under a sub-path deployment (no Vite `base` set).
- `package.json` (32 lines) — React 18.3, lucide-react; dev: Vite 5, TS 5, Tailwind 3, vitest, Playwright + axe. No `engines`, no lint/format script, **no e2e script** (Playwright must be invoked manually — how it gets forgotten). Caret ranges; lockfile resolves newer (vite 5.4.21, typescript 5.9.3).
- `package-lock.json` (3,172 lines, lockfile v3) — consistent with package.json name/version 0.2.0. Present but the whole `frontend-app/` is untracked, so reproducibility depends on committing it.
- `vite.config.ts` (23 lines) — dev proxy `/v1` + `/health` to `VITE_DEV_BACKEND_URL` (default 127.0.0.1:8000), preview 4173. Risks: `loadEnv(mode, cwd, '')` reads **all** env vars into the config process (`:10`) — safe only while nothing secret is referenced; preview has no proxy, so `npm run preview` chat fails unless the backend serves `dist/` same-origin (e2e mocks hide this); no `base`, no build sourcemap/chunk policy.
- `tsconfig.json` (1 line, minified JSON) — strict, noUnusedLocals/Parameters, bundler resolution. `include` covers only `src` + `vite.config.ts`: **`e2e/citizen.spec.ts` and `playwright.config.ts` are never type-checked**. `allowImportingTsExtensions` is set but unused; single-line formatting makes diffs unreadable.
- `tailwind.config.js` (26 lines) — ivory/paper/navy/gold palette, font stack (unloaded, above), 48px touch tokens. Content globs cover index + src. Clean.
- `postcss.config.js` (6 lines) — tailwind + autoprefixer. Clean.
- `playwright.config.ts` (27 lines) — mobile Pixel 7 + desktop Chrome, trace on failure, webServer builds+previews, `PLAYWRIGHT_CHROMIUM_PATH` escape hatch. Risks: `reuseExistingServer: true` (`:24`) can silently test a stale server; retries 0; no CI reporter/artefact config.
- `e2e/citizen.spec.ts` (128 lines, 12 tests × 2 projects) — mocked-SSE tests: load/overflow, round trip, XSS-as-text, empty, Hindi toggle keeps chat, shortcut, 429/500 retry UI, Enter-to-send, axe critical/serious, touch ≥44px, long-word overflow; asserts frontend never sends system-role messages (`:13-14`). Gaps: everything is mocked (no live backend, voice, mic, TTS, stop, new-chat, timeout, offline); axe runs only on initial English screen; touch threshold 44px vs the 48px design rule (`:109-118`); "focus visible" in the keyboard test name is never asserted (`:92-99`); assertion inside route handler (`:14`) may not fail the test cleanly. The transient `test-results/` showed 4 failures in the last local run — which tests is no longer recoverable since the folder was deleted mid-analysis; `docs/TEST_RESULTS.md`/`BUG_REGISTER.md` still claim Playwright not run.
- `.env.example` (6 lines) — correctly warns `VITE_*` ships to browser; dev backend default matches vite config. Clean.
- `.gitignore` (4 lines) — node_modules, dist, .env.local, tsbuildinfo. Missing `test-results/`, `playwright-report/`, `.env*` variants — traces with screenshots can be committed by accident.
- `README.md` (38 lines) — run/build/config + honest limits; says static page "remains the same-origin fallback served at /citizen" (`:5-6`) — serving claim depends on backend code outside scope; backend port 8000 here vs 8080 in older docs/roadmap.
- `public/favicon.svg` (1 line) — navy/gold mark, no text. Clean. `public/manifest.webmanifest` (1 line) — standalone PWA manifest, `lang: en` only, relative `start_url`/icon; but there is **no service worker**, so install/offline expectations the manifest creates are unmet.
- `dist/` (ignored build output: index 1,274 B, CSS 9,880 B, JS 165,145 B) and `tsconfig.tsbuildinfo`, `node_modules/` — present locally, correctly gitignored, but their presence plus untracked source means "what was tested" ≠ "what is in git". Bundle is a single JS chunk; no code-splitting (acceptable at this size, ~53 kB gzip per TEST_RESULTS).

## 6. Broken / dead / drift inventory (quick list)

- Dead: `tests/eval/` placeholder; `docs/.gitkeep`; `generate_valid_aadhaar`/`hashlib` imports in conftest; `allowImportingTsExtensions`; manifest-without-service-worker; `transfer_to_number` registered-but-undeployable (`test_schemas.py:21-22`) while handoff tests assert transfers succeed.
- Broken-by-contradiction: auth placeholder/status (finding 1); working hours (finding 4); `test_core_system.py:797` impossible assertion; `test_edge_cases.py:102-104` duplicate test; `test_services.py:171` hard-coded year; static frontend language-wipe (`frontend/index.html:103`).
- Drift pairs that will diverge: `frontend/index.html` vs `frontend-app/`; `docs/DECISIONS.md` vs `docs/DECISION_LOG.md`; `docs/MILESTONE_TRACKER.md` vs `docs/PROJECT_ROADMAP.md`; `docs/test_report.md` vs `docs/TEST_RESULTS.md`; en/hi KB (currently in numeric parity — keep it that way with a script, since no test guards it); i18n strings vs DESIGN_PROMPTS embedded strings.
- Untracked-everything risk: the entire citizen frontend and 11 docs exist only in this working tree. Until committed, every "implemented/fixed" claim in them is one `git clean` from gone, and reviewers cannot see the code the jury report scores.

## 7. What I did not verify

Backend/agent/rag/dashboard code (outside scope; only import targets and contradictions with in-scope files were checked), live Render/ElevenLabs/Pinecone state, official fee schedules against government sources (fees are flagged unverified, not corrected), and actual test execution. Numbers above (229 test functions, 40 KB files, manifest parity, bundle sizes) were counted by script from the files as read.

---

## Cycle 10 deliberate changes (26 Dec 2026, knowledge)

Justified in full in `docs/KNOWLEDGE_BENCHMARK.md` cycle 10 section.
Summary: working-hours finding 4 resolved as consistency, not truth —
canonical demo value Mon–Fri 09:00–17:00 in
`data/canonical_facts.json` (`unverified_demo`, no official source);
KB 6 files aligned 10:00→09:00 with unverified notes en+hi; guest FAQ
marked unverified; test mock/roadmap 8AM→9AM; Bengaluru seed
08:00–16:00 and Saturday 10:00–13:00 kept as named exceptions.
Keyword fixes from golden-eval probe: `pasport`, `licence` (Indian
spelling + Roman Hindi), `janm praman`/`janm`, `aadhaar` en+Roman,
`police verification`, guest Hindi `fees`/`fee`; bare `id` keyword
removed (`consider` false positive; `id card`/`identity card`/
`aadhaar` remain). New: `tests/test_golden_eval.py` (90 offline
tests), `scripts/citation_audit.py`, `docs/CITATION_AUDIT.md`
(40 files, 0 source/date metadata, 58/58 fee claims unverified).
No fee, source or government fact was invented; verification register
still pending Khushboo audit.
