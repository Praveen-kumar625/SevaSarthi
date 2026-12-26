"""
Custom LLM proxy server for ElevenLabs.

Translates between ElevenLabs' OpenAI-compatible request format
and LangGraph's streaming output. Follows the FDE team's blog
pattern: receive messages → run agent → stream filtered SSE chunks.

Run:
    uvicorn agent.server:app --reload --port 8000

Reference:
    https://elevenlabs.io/blog/practical-guide-open-source-agent-frameworks-and-elevenagents
"""

import hmac
import json
import threading
import os
import time
import uuid
from collections import defaultdict, deque

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from pydantic import BaseModel

from agent.graph import build_graph
from agent.logging_config import get_logger
from agent.tools.pii import redact_api_keys, redact_pii
from agent.prompts.loader import load_system_prompt, get_latest_version

logger = get_logger(__name__)

# Build graph without checkpointer — ElevenLabs is stateless and sends
# full message history with every request, so no server-side persistence needed.
_compiled_graph = build_graph()


# --- Circuit breaker (graceful degradation) ---
#
# Tracks consecutive LangGraph failures. When threshold is exceeded,
# proxy switches to Level 1 degradation: direct OpenAI call with
# system prompt, bypassing the graph.
#
# Levels:
#   0 — Healthy: full LangGraph agent
#   1 — Degraded: direct OpenAI LLM call (bypass graph)
#   2 — Down: ElevenLabs falls back to its default agent
#       (configured via backup_llm_config in deploy script)
#

_CB_THRESHOLD = 3          # consecutive failures before opening circuit
_CB_COOLDOWN_SECONDS = 60  # seconds before retrying LangGraph
_cb_failures = 0
_cb_opened_at: float | None = None


def _cb_record_success() -> None:
    """Reset circuit breaker on successful graph execution."""
    global _cb_failures, _cb_opened_at
    if _cb_failures > 0:
        logger.info(f"Circuit breaker reset after {_cb_failures} failures")
    _cb_failures = 0
    _cb_opened_at = None


def _cb_record_failure() -> None:
    """Record a graph failure. Opens circuit after threshold."""
    global _cb_failures, _cb_opened_at
    _cb_failures += 1
    if _cb_failures >= _CB_THRESHOLD and _cb_opened_at is None:
        _cb_opened_at = time.time()
        logger.warning(f"Circuit breaker OPEN — {_cb_failures} consecutive failures, switching to Level 1")


def _cb_is_open() -> bool:
    """Check if circuit breaker is open (Level 1 degradation active).

    Auto-closes after cooldown to allow retrying LangGraph.
    """
    global _cb_failures, _cb_opened_at
    if _cb_failures < _CB_THRESHOLD:
        return False
    # Allow retry after cooldown
    if _cb_opened_at and (time.time() - _cb_opened_at) > _CB_COOLDOWN_SECONDS:
        logger.info("Circuit breaker cooldown expired — retrying LangGraph")
        _cb_failures = 0
        _cb_opened_at = None
        return False
    return True


def _cb_status() -> dict:
    """Return circuit breaker state for health endpoint."""
    if _cb_is_open():
        return {"level": 1, "label": "degraded", "failures": _cb_failures}
    return {"level": 0, "label": "healthy", "failures": _cb_failures}


from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["60/minute"],  # Global: 60 requests/min per IP
)

app = FastAPI(
    title="Citizen Services Custom LLM",
    version="0.1.0",
    description="LangGraph agent exposed as OpenAI-compatible Custom LLM for ElevenLabs.",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# --- Security middleware ---

# CORS — restrict to ElevenLabs, local development, and the deployed
# citizen frontend origin(s) named in CITIZEN_FRONTEND_ORIGINS
# (comma-separated, e.g. a Cloudflare Pages URL). Same-origin serving
# at /citizen needs no entry here; this only covers a separately
# hosted frontend. No wildcard: the chat endpoint spends API quota.
_citizen_origins = [
    origin.strip()
    for origin in os.getenv("CITIZEN_FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://elevenlabs.io",
        "https://api.elevenlabs.io",
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:8080",
        *_citizen_origins,
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "X-SevaSarthi-Trusted", "X-User-Api-Key", "X-User-Api-Provider", "X-User-Api-Base-Url", "X-User-Api-Model"],
    allow_credentials=False,
)


@app.middleware("http")
async def security_headers(request, call_next):
    """Add security headers to every response (SOC2 / OWASP best practices)."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


# Mount government API routers on the same server.
# Single port = single ngrok tunnel = ElevenLabs can reach both
# Custom LLM (/v1/chat/completions) and Government API (/auth, /appointments, etc.)
from api.auth import router as auth_router
from api.handoff import router as handoff_router
from api.services import router as services_router
from api.twilio_webhook import router as twilio_router
from api.models import init_db

app.include_router(auth_router)
app.include_router(handoff_router)
app.include_router(services_router)
app.include_router(twilio_router)

# Ensure DB tables exist on startup
# Note: using on_event for simplicity since app already defined.
# Main api/server.py uses lifespan pattern.
@app.on_event("startup")
def _init_gov_db():
    init_db()


# --- Request model (OpenAI Chat Completions format) ---

class Message(BaseModel):
    role: str
    content: str | None = None

class ChatCompletionRequest(BaseModel):
    messages: list[Message]
    model: str = "langgraph-citizen-agent"
    temperature: float | None = 0.7
    max_tokens: int | None = None
    stream: bool | None = True
    tools: list[dict] | None = None  # System tools sent by ElevenLabs
    elevenlabs_extra_body: dict | None = None


# --- SSE helper (from FDE blog) ---

def sse_chunk(response_id: str, delta: dict, finish_reason: str | None = None) -> str:
    """Format a single SSE chunk in OpenAI chat completion format."""
    import time
    payload = {
        "id": response_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": "langgraph-citizen-agent",
        "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
    }
    return f"data: {json.dumps(payload)}\n\n"


# --- Request helpers ---

def _extract_conversation_id(request: ChatCompletionRequest) -> str:
    """Extract conversation ID from ElevenLabs extra body or generate one.

    Used for logging only — ElevenLabs is stateless and sends full
    message history with every request, so no server-side state needed.
    """
    if request.elevenlabs_extra_body:
        conv_id = str(request.elevenlabs_extra_body.get("conversation_id") or "")
        conv_id = "".join(c for c in conv_id if c.isalnum() or c in "-_")[:64]
        if conv_id:
            return conv_id
    return f"local-{uuid.uuid4().hex[:12]}"


def _extract_auth_state(request: ChatCompletionRequest) -> tuple[str, dict | None]:
    """Extract auth status and citizen profile from extra body."""
    if request.elevenlabs_extra_body:
        auth_status = request.elevenlabs_extra_body.get("auth_status", "unauthenticated")
        profile = request.elevenlabs_extra_body.get("citizen_profile")
        return auth_status, profile
    return "unauthenticated", None


def _extract_language(request: ChatCompletionRequest) -> str:
    """Extract conversation language.

    Priority:
    1. ElevenLabs extra_body (set by platform language_detection tool)
    2. Default to 'en' (English is primary demo language)

    We do NOT try to detect language from message text — short sentences
    get misclassified. ElevenLabs' native language_detection system tool
    handles switching when needed.
    """
    if request.elevenlabs_extra_body:
        language = str(request.elevenlabs_extra_body.get("language", "en")).lower()
        if language.startswith("hi"):
            return "hi"
    return "en"




# --- BYOK helpers (citizen's own API key; see docs/BYOK.md) ---

def _is_provider_auth_error(exc: Exception) -> bool:
    """True when the provider rejected the API key itself.

    OpenAI/Anthropic/OpenRouter/DeepSeek/Groq answer 401
    (OpenRouter sometimes 403); Google Gemini answers 400 with an
    API-key message; Azure answers 401 with a subscription-key
    message. Only the key-rejection shapes count, so a provider
    outage still trips the shared circuit breaker as before.
    """
    if getattr(exc, "status_code", None) in (401, 403):
        return True
    if type(exc).__name__ == "AuthenticationError":
        return True
    message = str(exc).lower()
    return any(
        phrase in message
        for phrase in (
            "incorrect api key",
            "invalid api key",
            "api key not valid",
            "api_key_invalid",
            "invalid x-api-key",
            "authentication_error",
            "invalid subscription key",
            "access denied due to invalid",
        )
    )


def _byok_rejected_text(language: str) -> str:
    if language == "hi":
        return (
            "आपकी API key स्वीकार नहीं हुई। कृपया सही provider चुनकर key, endpoint और model "
            "जाँचिए और फिर कोशिश कीजिए, या सेटिंग से key हटाकर सर्वर की key से बात कीजिए।"
        )
    return (
        "Your API key was not accepted. Please check that the right provider is selected and check the key, "
        "endpoint and model, then try again — or remove it in settings to use the server key."
    )


# --- Level 1 fallback (direct provider call, bypass LangGraph) ---

async def _level1_fallback(messages: list, language: str):
    """Level 1 degradation: direct provider call with system prompt.

    Bypasses LangGraph graph — no intent routing, no tool chaining,
    no deterministic flows. Just a simple LLM conversation with the
    system prompt for basic citizen guidance.
    """
    from openai import AsyncOpenAI

    system_prompt = load_system_prompt(language=language, version=get_latest_version())
    openai_messages = [{"role": "system", "content": system_prompt}]

    for m in messages:
        if isinstance(m, HumanMessage):
            openai_messages.append({"role": "user", "content": m.content})
        elif isinstance(m, AIMessage):
            openai_messages.append({"role": "assistant", "content": m.content or ""})

    from agent.nodes.utils import (
        byok_provider_config,
        get_user_api_key,
        get_user_api_provider,
    )

    user_key = get_user_api_key()
    config = byok_provider_config(get_user_api_provider())
    try:
        # BYOK: this request's own key + provider endpoint (allowlisted
        # for fixed providers, validated citizen endpoint for custom
        # ones) when supplied, else server env. Key never logged/stored.
        if user_key:
            client_kwargs = {"api_key": user_key}
            if config["base_url"]:
                client_kwargs["base_url"] = config["base_url"]
            if config.get("custom"):
                # Citizen-supplied endpoint: never follow a redirect
                # to another (possibly internal) address.
                import httpx

                client_kwargs["http_client"] = httpx.AsyncClient(
                    follow_redirects=False, trust_env=False
                )
            client = AsyncOpenAI(**client_kwargs)
            model = config["fallback_model"]
        else:
            client = AsyncOpenAI()
            model = "gpt-4o-mini"
        response = await client.chat.completions.create(
            model=model,
            messages=openai_messages,
            stream=True,
            temperature=0.7,
            max_tokens=512,
        )
        async for chunk in response:
            delta_content = chunk.choices[0].delta.content
            if delta_content:
                yield delta_content

    except Exception as e:
        if user_key:
            # Never log a provider message that might echo the key.
            logger.error(f"Level 1 fallback error (BYOK): {type(e).__name__}")
            if _is_provider_auth_error(e):
                yield _byok_rejected_text(language)
                return
        else:
            logger.error(f"Level 1 fallback error: {e}")
        if language == "en":
            yield "We are experiencing technical difficulties. Please try again later."
        else:
            yield "तकनीकी समस्या आ रही है। कृपया कुछ समय बाद फिर कोशिश करें।"


# --- Citizen page + simple abuse guard ---
_CITIZEN_PAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend", "index.html")
_chat_hits = defaultdict(deque)
_chat_hits_lock = threading.Lock()
_RATE_LIMIT = 20            # chat requests per IP ...
_RATE_WINDOW_SECONDS = 60   # ... per rolling minute
_MAX_CHAT_BODY_BYTES = 256 * 1024
_MAX_HISTORY_CHARS = 64_000


def _rate_guard_allow(ip: str, now: float | None = None) -> bool:
    """One chat request slot for this IP, or False when over limit.

    Lock-guarded so concurrent requests (threads/workers in one
    process) cannot race past the limit, and idle IPs are swept once
    the table grows, so one deque per IP is not kept forever. Still
    in-memory: resets on restart, per-process (BUG-06, accepted).
    """
    if now is None:
        now = time.time()
    with _chat_hits_lock:
        if len(_chat_hits) > 1024:
            idle = [
                key
                for key, hits in _chat_hits.items()
                if not hits or now - hits[-1] > _RATE_WINDOW_SECONDS
            ]
            for key in idle:
                del _chat_hits[key]
        hits = _chat_hits[ip]
        while hits and now - hits[0] > _RATE_WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= _RATE_LIMIT:
            return False
        hits.append(now)
        return True

@app.get("/", include_in_schema=False)
@app.get("/citizen", include_in_schema=False)
def citizen_page():
    """Public citizen chat page, served same-origin as the chat API."""
    return FileResponse(_CITIZEN_PAGE, media_type="text/html")

@app.middleware("http")
async def chat_rate_guard(request, call_next):
    if request.method == "POST" and request.url.path in ("/v1/chat/completions", "/chat/completions"):
        # Reject an oversized declared body before JSON parsing spends
        # memory on it. Chunked bodies carry no Content-Length; the
        # per-message/total history caps in the endpoint still apply.
        try:
            declared = int(request.headers.get("content-length") or 0)
        except ValueError:
            declared = 0
        if declared > _MAX_CHAT_BODY_BYTES:
            return JSONResponse({"detail": "Message too large."}, status_code=413)
        forwarded = request.headers.get("x-forwarded-for") if os.getenv("TRUST_PROXY_HEADERS") == "true" else None
        ip = (forwarded or (request.client.host if request.client else "unknown")).split(",")[0].strip()
        if not _rate_guard_allow(ip):
            return JSONResponse({"detail": "Too many messages. Please wait a minute."}, status_code=429)
    return await call_next(request)

def _is_trusted_client(headers) -> bool:
    """Only a server-side shared secret may assert auth/profile/system data.

    Public citizen browsers must never be able to claim an authenticated
    citizen or inject system messages. Configure the same secret as a
    custom header in the trusted voice provider; never ship it to a
    browser. Without the secret, every caller is treated as public.
    """
    secret = os.getenv("TRUSTED_CLIENT_SECRET", "")
    supplied = headers.get("x-sevasarthi-trusted", "")
    return bool(secret) and hmac.compare_digest(supplied, secret)


# --- Endpoint ---

@app.post("/v1/chat/completions")
@app.post("/chat/completions")
async def chat_completions(request: ChatCompletionRequest, http_request: Request):
    """OpenAI-compatible chat completions endpoint for ElevenLabs Custom LLM."""
    if not request.messages or len(request.messages) > 40:
        return JSONResponse({"detail": "Invalid message history."}, status_code=422)
    for _m in request.messages:
        if _m.role not in ("user", "assistant", "system") or len(_m.content or "") > 4000:
            return JSONResponse({"detail": "Invalid message."}, status_code=422)
    if sum(len(_m.content or "") for _m in request.messages) > _MAX_HISTORY_CHARS:
        return JSONResponse({"detail": "Invalid message history."}, status_code=422)
    if not any(_m.role == "user" and (_m.content or "").strip() for _m in request.messages):
        return JSONResponse({"detail": "A user message is required."}, status_code=422)
    conversation_id = _extract_conversation_id(request)
    language = _extract_language(request)
    # BYOK: optional citizen-supplied key/provider (plus endpoint
    # and model for the custom providers) for this request only.
    # Validated here, bound to the stream's context below, and
    # never stored, logged, or returned. Absent headers = server
    # key. Validation can resolve DNS for a custom endpoint, so it
    # runs in a threadpool instead of blocking the event loop.
    from starlette.concurrency import run_in_threadpool

    from agent.nodes.utils import validate_byok_request

    try:
        (
            user_api_key,
            user_api_provider,
            user_api_base_url,
            user_api_model,
        ) = await run_in_threadpool(
            validate_byok_request,
            http_request.headers.get("x-user-api-key"),
            http_request.headers.get("x-user-api-provider"),
            http_request.headers.get("x-user-api-base-url"),
            http_request.headers.get("x-user-api-model"),
        )
    except ValueError:
        return JSONResponse(
            {
                "detail": (
                    "Invalid API key, provider, endpoint or model. "
                    "Please check your provider choice, key, endpoint "
                    "and model in settings. Custom endpoints must be "
                    "a public https address. / API key, provider, "
                    "endpoint या model सही नहीं है। कृपया सेटिंग में "
                    "सही provider चुनकर अपनी key, endpoint और model "
                    "जाँचिए। Custom endpoint सार्वजनिक https पता "
                    "होना चाहिए।"
                )
            },
            status_code=422,
        )
    trusted_client = _is_trusted_client(http_request.headers)
    if trusted_client:
        auth_status, citizen_profile = _extract_auth_state(request)
    else:
        # Public browsers get language + conversation id only. Auth,
        # profile and system-role claims are ignored, not trusted.
        auth_status, citizen_profile = "unauthenticated", None
        request.messages = [m for m in request.messages if m.role != "system"]

    # Language switching is handled by ElevenLabs' native language_detection
    # system tool — we don't detect or trigger switches ourselves.

    # Log only that BYOK was used — never the key, endpoint or model.
    # Provider id is not a secret; the rest is never logged.
    logger.info(f"Custom LLM request | conv={conversation_id} | messages={len(request.messages)} | lang={language} | byok={user_api_provider or 'no'}")
    # Log system prompt and extract dynamic variables
    system_prompt_content = ""
    for msg in (request.messages[:2] if trusted_client else []):
        if msg.role == "system":
            system_prompt_content = msg.content or ""
            logger.info(f"System prompt length: {len(system_prompt_content)}")

    # Convert request messages to LangGraph format
    lc_messages = []
    for msg in request.messages:
        # A BYOK key pasted into the chat body (instead of the
        # settings header) must never reach the graph, the model, or
        # analytics. Other identifiers stay: the auth flow reads
        # Aadhaar last-4/DOB from the conversation by design.
        content = redact_api_keys(msg.content or "")
        if msg.role == "user":
            lc_messages.append(HumanMessage(content=content))
        elif msg.role == "assistant":
            lc_messages.append(AIMessage(content=content))
        elif msg.role == "system":
            lc_messages.append(SystemMessage(content=content))

    # Extract citizen profile from system prompt dynamic variables.
    # ElevenLabs injects {{first_name}} etc. into system prompt after
    # successful auth via workflow dispatch tool. This is checked on
    # EVERY turn so authenticated state persists across the conversation.
    import re

    # Extract workflow node from "Specific goal" in system prompt.
    # ElevenLabs injects each subagent's additional_prompt as "Specific goal".
    # We use [NODE:xxx] markers to route directly to the right LangGraph node.
    workflow_node = None
    if system_prompt_content:
        node_match = re.search(r'\[NODE:(\w+)\]', system_prompt_content)
        if node_match:
            workflow_node = node_match.group(1)
            logger.info(f"Workflow node detected: {workflow_node}")

        # Extract citizen profile from dynamic variables
        name_match = re.search(r'Citizen name:\s*(\w+)', system_prompt_content)
        id_match = re.search(r'Citizen ID:\s*(\d+)', system_prompt_content)
        ref_match = re.search(r'Application ref:\s*([\w-]+)', system_prompt_content)
        status_match = re.search(r'Application status:\s*(\w+)', system_prompt_content)

        if name_match:
            auth_status = "authenticated"
            _citizen_id = int(id_match.group(1)) if id_match else None
            citizen_profile = {
                "first_name": name_match.group(1),
                "citizen_id": _citizen_id,
                "application_ref": ref_match.group(1) if ref_match else "",
                "application_status": status_match.group(1) if status_match else "",
                "gender": "M",  # default, overridden below if DB available
            }
            # Look up gender from DB
            if _citizen_id:
                try:
                    from api.models import Citizen, SessionLocal
                    _gdb = SessionLocal()
                    _cit = _gdb.query(Citizen).filter(Citizen.id == _citizen_id).first()
                    if _cit and hasattr(_cit, "gender"):
                        citizen_profile["gender"] = _cit.gender
                    _gdb.close()
                except Exception:
                    pass
            logger.info("Authenticated via dynamic variables | profile fields: "
                        f"{sorted(citizen_profile)}")

    # Detect post-auth first turn: if many messages (>8) and last user
    # message is an auth artifact (single letter, short number), find the
    # user's ORIGINAL request from the beginning of conversation.
    if lc_messages and len(request.messages) > 8 and auth_status == "authenticated":
        user_msgs = [m for m in lc_messages if isinstance(m, HumanMessage)]
        if user_msgs:
            last_content = user_msgs[-1].content.strip()
            is_auth_artifact = len(last_content) <= 4

            if is_auth_artifact:
                def _is_auth_data(text: str) -> bool:
                    t = text.strip().lower()
                    if len(t) <= 4:
                        return True
                    if re.match(r'^\d{1,2}[\s/.\-]\w+[\s/.\-]\d{4}$', t):
                        return True
                    if t.replace(" ", "").replace("-", "").replace(".", "").isdigit():
                        return True
                    return False

                original_request = None
                for m in user_msgs:
                    content = m.content.strip()
                    if not _is_auth_data(content):
                        original_request = content
                        break

                if original_request:
                    logger.info(f"Post-auth first turn — using original request | len={len(original_request)}")
                    lc_messages = [HumanMessage(content=original_request)]

    # ElevenLabs sends full message history with every request (stateless).
    # Pass all messages to the graph — no checkpointer needed.
    graph = _compiled_graph

    async def _stream_body():
        response_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        has_tool_calls = False

        yield sse_chunk(response_id, {"role": "assistant"})

        # Buffer words — give TTS something to say while LangGraph processes.
        # Prevents dead air during the 2-5 second graph execution.
        if auth_status == "authenticated" and not _cb_is_open():
            import asyncio
            yield sse_chunk(response_id, {"content": "Let me check that for you. "})
            await asyncio.sleep(0.05)

        if _cb_is_open():
            # Level 1 degradation: bypass LangGraph, direct provider call
            logger.warning(f"Circuit breaker open — using Level 1 fallback | conv={conversation_id}")
            async for chunk in _level1_fallback(lc_messages, language):
                yield sse_chunk(response_id, {"content": chunk})
        else:
            try:
                graph_input = {"messages": lc_messages, "language": language}

                if workflow_node:
                    graph_input["workflow_node"] = workflow_node

                if auth_status != "unauthenticated":
                    graph_input["auth_status"] = auth_status
                if citizen_profile:
                    graph_input["citizen_profile"] = citizen_profile

                # Step 1: LangGraph determines intent, runs tools, gets context
                # (no LLM streaming here — just routing + tool calls)
                import time as _time
                _start = _time.time()
                result = await graph.ainvoke(graph_input)
                _elapsed_ms = int((_time.time() - _start) * 1000)

                final_messages = result.get("messages", [])
                if not final_messages:
                    yield sse_chunk(response_id, {"content": "Something went wrong. Please try again." if language == "en" else "कुछ समस्या आ गई है। कृपया फिर कोशिश करें।"})
                else:
                    last_msg = final_messages[-1]
                    tool_calls = getattr(last_msg, "additional_kwargs", {}).get("tool_calls")

                    if tool_calls:
                        has_tool_calls = True
                        tool_calls_delta = [
                            {
                                "index": i,
                                "id": tc.get("id", f"call_{uuid.uuid4().hex[:8]}"),
                                "type": "function",
                                "function": {
                                    "name": tc["function"]["name"],
                                    "arguments": tc["function"]["arguments"],
                                },
                            }
                            for i, tc in enumerate(tool_calls)
                        ]
                        yield sse_chunk(response_id, {"tool_calls": tool_calls_delta})

                    # Step 2: Stream the response sentence by sentence with
                    # small delays between sentences. This gives ElevenLabs TTS
                    # time to process each sentence before the next arrives —
                    # mimicking real LLM token-by-token timing.
                    content = getattr(last_msg, "content", None)
                    if content and content.strip():
                        import asyncio
                        # Split by sentence boundaries
                        import re
                        sentences = re.split(r'(?<=[.!?])\s+', content.strip())

                        for i, sentence in enumerate(sentences):
                            if sentence.strip():
                                yield sse_chunk(response_id, {"content": sentence + " "})
                                # Small delay between sentences for TTS processing
                                if i < len(sentences) - 1:
                                    await asyncio.sleep(0.08)

                _cb_record_success()

                # Log analytics
                try:
                    from api.models import ConversationLog, SessionLocal
                    _db = SessionLocal()
                    _db.add(ConversationLog(
                        conversation_id=conversation_id,
                        intent=result.get("current_intent", ""),
                        workflow_node=workflow_node or "",
                        auth_status=auth_status,
                        citizen_id=citizen_profile.get("citizen_id") if citizen_profile else None,
                        language=language,
                        message_count=len(request.messages),
                        response_time_ms=_elapsed_ms,
                        # Defence in depth: faq_answer already
                        # redacts, but no node's raw query is stored.
                        rag_query=(
                            redact_pii(result["rag_query"])
                            if result.get("rag_query")
                            else None
                        ),
                        rag_score=result.get("rag_score"),
                        intent_classify_ms=result.get("timing_intent_classify"),
                        service_node_name=result.get("service_node_name"),
                        tool_chain_triggered=result.get("tool_chain_triggered"),
                        api_calls_count=result.get("api_calls_count"),
                    ))
                    _db.commit()
                    _db.close()
                except Exception as _e:
                    logger.warning(f"Analytics log failed: {_e}")

            except Exception as e:
                if user_api_key and _is_provider_auth_error(e):
                    # The citizen's own key was rejected: say so plainly,
                    # never echo the key/provider message, and do not
                    # count it against the shared circuit breaker — one
                    # bad personal key must not degrade everyone else.
                    logger.error("Graph execution error (BYOK key rejected)")
                    yield sse_chunk(response_id, {"content": _byok_rejected_text(language)})
                else:
                    if user_api_key:
                        logger.error(f"Graph execution error (BYOK): {type(e).__name__}")
                    else:
                        logger.error(f"Graph execution error: {e}")
                    _cb_record_failure()
                    yield sse_chunk(response_id, {"content": "Something went wrong. Please try again." if language == "en" else "कुछ समस्या आ गई है। कृपया फिर कोशिश करें।"})

        finish_reason = "tool_calls" if has_tool_calls else "stop"
        yield sse_chunk(response_id, {}, finish_reason=finish_reason)
        yield "data: [DONE]\n\n"

    async def stream():
        # Bind the BYOK key to this request's context for exactly the
        # life of the stream, then reset it — even on disconnect.
        from agent.nodes.utils import reset_user_api_key, set_user_api_key

        token = set_user_api_key(
            user_api_key,
            user_api_provider,
            user_api_base_url,
            user_api_model,
        )
        try:
            async for chunk in _stream_body():
                yield chunk
        finally:
            reset_user_api_key(token)

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/health")
def health():
    cb = _cb_status()
    return {
        "status": cb["label"],
        "agent": "langgraph-citizen-services",
        "degradation_level": cb["level"],
        "consecutive_failures": cb["failures"],
    }
