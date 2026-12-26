"""
Shared utilities for graph nodes.
"""

# Author: Praveen Kumar Jayswal

from datetime import datetime
import contextvars
import os
import re


# Author: Praveen Kumar Jayswal — convert date to spoken format
def format_date_spoken(date_str: str) -> str:
    """Convert YYYY-MM-DD to spoken format: 'April sixteenth, twenty twenty-six'."""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        day = dt.day
        suffix = "th" if 11 <= day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
        return f"{dt.strftime('%B')} {day}{suffix}"
    except (ValueError, TypeError):
        return date_str


def format_time_spoken(time_str: str) -> str:
    """Convert HH:MM to spoken format: '8 AM', '2 PM'."""
    try:
        dt = datetime.strptime(time_str, "%H:%M")
        hour = dt.hour
        if hour == 0:
            return "twelve AM"
        elif hour < 12:
            return f"{hour} AM"
        elif hour == 12:
            return "twelve PM"
        else:
            return f"{hour - 12} PM"
    except (ValueError, TypeError):
        return time_str


def get_honorific(profile: dict, language: str = "en") -> str:
    """Build honorific name from citizen profile.

    Returns "Mr. John" / "Ms. Sarah" for English (en),
    "Shri Rajesh" / "Smt. Priya" for Hindi (hi).
    Default language is English.
    """
    first_name = profile.get("first_name", "")
    gender = profile.get("gender", "M")

    if language == "hi":
        title = "Shri" if gender == "M" else "Smt."
        return f"{title} {first_name}"
    # English (Indian English) default
    title = "Mr." if gender == "M" else "Ms."
    return f"{title} {first_name}"


# Author: Praveen Kumar Jayswal — track completed intents in state
def mark_completed(state: dict, intent: str) -> list:
    """Add intent to completed list if not already there."""
    completed = list(state.get("completed_intents", []))
    if intent not in completed:
        completed.append(intent)
    return completed


_llm_cache: dict = {}

# --- BYOK: the citizen's own API key, for one request only ---
#
# The chat endpoint validates the X-User-Api-Key and
# X-User-Api-Provider headers and sets this
# contextvar for the duration of that request's stream; graph nodes
# keep calling get_llm() unchanged and pick the key up from here.
# Contextvars propagate through LangGraph's sync-node executor and
# stay isolated between concurrent requests (verified in
# tests/test_byok.py). The key is never stored, logged, cached, or
# returned: a client built with it is created fresh per call and
# dropped with the request. See docs/BYOK.md.
_user_api_key: contextvars.ContextVar = contextvars.ContextVar(
    "sevasarthi_user_api_key", default=None
)
_user_api_provider: contextvars.ContextVar = contextvars.ContextVar(
    "sevasarthi_user_api_provider", default=None
)

# Server-side allowlist, same provider idea as AURORA's settings
# picker: the citizen chooses a provider and pastes that provider's
# key, but never a model or base URL. Every base URL below is the
# provider's own OpenAI-compatible endpoint, fixed here, so the
# citizen's key can only ever be sent to the provider they picked
# (no SSRF / key-exfiltration route). Model defaults follow
# AURORA's PROVIDER_INFO where SevaSarthi has no tuned default of
# its own; OpenAI keeps the tuned gpt-4o / gpt-4o-mini pair.
BYOK_PROVIDERS = {
    "openai": {
        "label": "OpenAI",
        "model": "gpt-4o",
        "fallback_model": "gpt-4o-mini",
        "base_url": None,
    },
    "gemini": {
        "label": "Google Gemini",
        "model": "gemini-3-flash-preview",
        "fallback_model": "gemini-3-flash-preview",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "model": "claude-haiku-4-5-20251001",
        "fallback_model": "claude-haiku-4-5-20251001",
        "base_url": "https://api.anthropic.com/v1/",
    },
    "openrouter": {
        "label": "OpenRouter",
        "model": "deepseek/deepseek-chat",
        "fallback_model": "deepseek/deepseek-chat",
        "base_url": "https://openrouter.ai/api/v1",
    },
}

# Friendly names a citizen might send; canonical id is the key.
_PROVIDER_ALIASES = {"google": "gemini", "claude": "anthropic"}


def validate_user_api_provider(raw: str | None, *, has_key: bool) -> str | None:
    """Normalise the X-User-Api-Provider header.

    No key = no provider (server key path), whatever was sent.
    Key without a provider = OpenAI, so keys saved by the earlier
    OpenAI-only UI keep working. Unknown provider raises ValueError
    without echoing the supplied value.
    """
    if not has_key:
        return None
    provider = (raw or "").strip().lower()
    if not provider:
        return "openai"
    provider = _PROVIDER_ALIASES.get(provider, provider)
    if provider not in BYOK_PROVIDERS:
        raise ValueError("unknown user api provider")
    return provider

# 10-300 chars, no whitespace. Covers OpenAI-style keys
# (sk-..., sk-proj-...) and similar provider tokens; anything with
# spaces, quotes or control characters is rejected before use.
_USER_KEY_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-+/=]{9,299}$")


def validate_user_api_key(raw: str | None) -> str | None:
    """Normalise a user-supplied API key header.

    Returns None when the header is absent/blank (use the server
    key). Raises ValueError when a key was supplied but is malformed;
    the error never echoes the supplied value.
    """
    if raw is None:
        return None
    key = raw.strip()
    if not key:
        return None
    if not _USER_KEY_RE.match(key):
        raise ValueError("malformed user api key")
    return key


def set_user_api_key(key: str | None, provider: str | None = None):
    """Bind a validated user key + provider to this request context.

    Returns the token the caller must pass to reset_user_api_key()
    when the request finishes. A key with no provider means OpenAI
    (keys saved before the provider picker existed).
    """
    if key and provider is None:
        provider = "openai"
    return (_user_api_key.set(key), _user_api_provider.set(provider))


def reset_user_api_key(token) -> None:
    key_token, provider_token = token
    _user_api_key.reset(key_token)
    _user_api_provider.reset(provider_token)


def get_user_api_key() -> str | None:
    return _user_api_key.get()


def get_user_api_provider() -> str | None:
    """Canonical BYOK provider id for this request, or None."""
    if not _user_api_key.get():
        return None
    return _user_api_provider.get() or "openai"


def byok_provider_config(provider: str | None) -> dict:
    """Allowlisted model/base_url for a provider id (default OpenAI)."""
    return BYOK_PROVIDERS.get(provider or "openai", BYOK_PROVIDERS["openai"])


def get_llm(temperature: float = 0, api_key: str | None = None):
    """Return a ChatOpenAI client for a temperature.

    Created on first use, not at import time, so importing the graph
    (and starting the server) works without OPENAI_API_KEY; only an
    actual LLM call fails, with a clear error.

    Key precedence: explicit api_key argument, then the BYOK
    contextvar for this request, then the server OPENAI_API_KEY.
    A user key is never put in the shared cache — that would retain
    one citizen's secret in process memory and could leak it into
    another citizen's request. The model stays the server default;
    user-chosen model/base_url are deliberately not accepted
    (docs/BYOK.md).
    """
    user_key = api_key or _user_api_key.get()
    if user_key:
        from langchain_openai import ChatOpenAI

        # Explicit api_key argument = OpenAI; contextvar key carries
        # the citizen's chosen provider from the allowlist above.
        provider = None if api_key else get_user_api_provider()
        config = byok_provider_config(provider)
        kwargs = {
            "model": config["model"],
            "temperature": temperature,
            "api_key": user_key,
        }
        if config["base_url"]:
            kwargs["base_url"] = config["base_url"]
        return ChatOpenAI(**kwargs)
    if temperature not in _llm_cache:
        if not os.getenv("OPENAI_API_KEY", "").strip():
            raise RuntimeError(
                "OPENAI_API_KEY is not set — LLM nodes cannot run "
                "until it is configured."
            )
        from langchain_openai import ChatOpenAI

        _llm_cache[temperature] = ChatOpenAI(model="gpt-4o", temperature=temperature)
    return _llm_cache[temperature]


def api_base() -> str:
    """Government API base URL.

    Production mounts the API routers in this same process on
    Render's $PORT, so the default is this process itself.
    GOV_API_BASE_URL overrides it when the API runs separately.
    Local default keeps the historical 8080 behaviour.
    """
    configured = os.getenv("GOV_API_BASE_URL", "").strip().rstrip("/")
    if configured:
        return configured
    return f"http://127.0.0.1:{os.getenv('PORT', '8080')}"


def trusted_headers() -> dict:
    """Header proving this server-side node may use citizen_id APIs.

    The secret lives only in the backend environment; it is never
    sent to a browser. Empty when unset (explicit demo mode only).
    """
    secret = os.getenv("TRUSTED_CLIENT_SECRET", "")
    return {"X-SevaSarthi-Trusted": secret} if secret else {}
