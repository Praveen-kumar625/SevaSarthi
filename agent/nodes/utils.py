"""
Shared utilities for graph nodes.
"""

# Author: Praveen Kumar Jayswal

from datetime import datetime
import contextvars
import ipaddress
import os
import re
import socket
from urllib.parse import urlparse, urlunparse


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
# The chat endpoint validates the X-User-Api-Key /
# X-User-Api-Provider headers (plus X-User-Api-Base-Url /
# X-User-Api-Model for the custom-endpoint providers) and sets
# these contextvars for the duration of that request's stream;
# graph nodes keep calling get_llm() unchanged and pick the key
# up from here. Contextvars propagate through LangGraph's
# sync-node executor and stay isolated between concurrent
# requests (verified in tests/test_byok.py). The key is never
# stored, logged, cached, or returned: a client built with it is
# created fresh per call and dropped with the request. See
# docs/BYOK.md.
_user_api_key: contextvars.ContextVar = contextvars.ContextVar(
    "sevasarthi_user_api_key", default=None
)
_user_api_provider: contextvars.ContextVar = contextvars.ContextVar(
    "sevasarthi_user_api_provider", default=None
)
_user_api_base_url: contextvars.ContextVar = contextvars.ContextVar(
    "sevasarthi_user_api_base_url", default=None
)
_user_api_model: contextvars.ContextVar = contextvars.ContextVar(
    "sevasarthi_user_api_model", default=None
)

# Provider allowlist, same provider idea as AURORA's settings
# picker. Two kinds:
#
# - Fixed providers: the citizen picks a provider and pastes that
#   provider's key, never a model or base URL. Every base URL is
#   the provider's own OpenAI-compatible endpoint, fixed here, so
#   the key can only ever be sent to the provider they picked.
#   Model defaults follow AURORA's PROVIDER_INFO where SevaSarthi
#   has no tuned default of its own; OpenAI keeps the tuned
#   gpt-4o / gpt-4o-mini pair.
# - Custom-endpoint providers ("custom": True): Azure AI Foundry,
#   a generic OpenAI-compatible endpoint, and Ollama. These have
#   no single public endpoint (the citizen's own Azure resource /
#   gateway / Ollama host), so the citizen also supplies a base
#   URL and optionally a model. That re-opens the SSRF question,
#   so the base URL goes through strict validation below
#   (validate_user_api_base_url): public https only, no
#   localhost/private/reserved hosts, Azure hosts restricted to
#   Azure suffixes, redirects refused at call time.
#
# AURORA's local defaults for the custom providers
# (http://localhost:8080/v1, http://localhost:11434) cannot work
# here: SevaSarthi's backend runs on a public Render server, so
# "localhost" would mean the Render box, not the citizen's
# machine. The citizen must expose a public https endpoint
# (e.g. a tunnel or hosted gateway) — docs/BYOK.md says so
# plainly in the UI copy too.
BYOK_PROVIDERS = {
    "openai": {
        "label": "OpenAI",
        "model": "gpt-4o",
        "fallback_model": "gpt-4o-mini",
        "base_url": None,
        "custom": False,
        "key_required": True,
    },
    "gemini": {
        "label": "Google Gemini",
        "model": "gemini-3-flash-preview",
        "fallback_model": "gemini-3-flash-preview",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "custom": False,
        "key_required": True,
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "model": "claude-haiku-4-5-20251001",
        "fallback_model": "claude-haiku-4-5-20251001",
        "base_url": "https://api.anthropic.com/v1/",
        "custom": False,
        "key_required": True,
    },
    "openrouter": {
        "label": "OpenRouter",
        "model": "deepseek/deepseek-chat",
        "fallback_model": "deepseek/deepseek-chat",
        "base_url": "https://openrouter.ai/api/v1",
        "custom": False,
        "key_required": True,
    },
    "deepseek": {
        "label": "DeepSeek",
        "model": "deepseek-chat",
        "fallback_model": "deepseek-chat",
        "base_url": "https://api.deepseek.com",
        "custom": False,
        "key_required": True,
    },
    "groq": {
        "label": "Groq",
        "model": "llama-3.3-70b-versatile",
        "fallback_model": "llama-3.3-70b-versatile",
        "base_url": "https://api.groq.com/openai/v1",
        "custom": False,
        "key_required": True,
    },
    "azure_foundry": {
        "label": "Azure AI Foundry",
        "model": "mistral-large-latest",
        "fallback_model": "mistral-large-latest",
        "base_url": None,  # citizen's own Azure resource, required
        "custom": True,
        "key_required": True,
    },
    "openai_compatible": {
        "label": "OpenAI-compatible (custom)",
        "model": "custom-model",
        "fallback_model": "custom-model",
        "base_url": None,  # citizen's own gateway, required
        "custom": True,
        "key_required": False,
    },
    "ollama": {
        "label": "Ollama (custom endpoint)",
        "model": "gemma3:4b",
        "fallback_model": "gemma3:4b",
        "base_url": None,  # citizen's own Ollama host, required
        "custom": True,
        "key_required": False,
    },
}

BYOK_CUSTOM_PROVIDERS = frozenset(
    pid for pid, cfg in BYOK_PROVIDERS.items() if cfg["custom"]
)

# Sent as the API key when a key-optional custom endpoint needs
# none: the OpenAI client refuses an empty key, and Ollama /
# keyless gateways ignore the Authorization header. It is not a
# secret and is never shown to the citizen as a saved key.
BYOK_NO_KEY_SENTINEL = "sevasarthi-no-key"

# Friendly names a citizen might send; canonical id is the key.
_PROVIDER_ALIASES = {
    "google": "gemini",
    "claude": "anthropic",
    "azure": "azure_foundry",
    "foundry": "azure_foundry",
    "custom": "openai_compatible",
}


def _normalise_provider(raw: str | None) -> str:
    provider = (raw or "").strip().lower()
    return _PROVIDER_ALIASES.get(provider, provider)


def validate_user_api_provider(raw: str | None, *, has_key: bool) -> str | None:
    """Normalise the X-User-Api-Provider header.

    No key = no provider (server key path), whatever was sent.
    Key without a provider = OpenAI, so keys saved by the earlier
    OpenAI-only UI keep working. Unknown provider raises ValueError
    without echoing the supplied value. The endpoint uses
    validate_byok_request(), which also covers the key-optional
    custom providers; this stays for the fixed-provider rule.
    """
    if not has_key:
        return None
    provider = _normalise_provider(raw)
    if not provider:
        return "openai"
    if provider not in BYOK_PROVIDERS:
        raise ValueError("unknown user api provider")
    return provider

# 10-300 chars, no whitespace. Covers OpenAI-style keys
# (sk-..., sk-proj-...), Groq keys (gsk_...) and similar provider
# tokens; anything with spaces, quotes or control characters is
# rejected before use.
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


# Model ids: 1-128 chars, starting alphanumeric, then the
# characters real model ids use (dots, dashes, underscores, and
# "/" + ":" for namespaced / Ollama-tagged ids such as
# deepseek/deepseek-chat and gemma3:4b). No whitespace, quotes or
# control characters, so the value is safe in a JSON body/header.
_USER_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


def validate_user_api_model(raw: str | None) -> str | None:
    """Normalise the X-User-Api-Model header (custom providers).

    Absent/blank = None (the provider's default model applies).
    Malformed raises ValueError without echoing the value.
    """
    if raw is None:
        return None
    model = raw.strip()
    if not model:
        return None
    if (
        not _USER_MODEL_RE.match(model)
        or ".." in model
        or "//" in model
        or model.endswith((".", ":", "/", "-"))
    ):
        raise ValueError("malformed user api model")
    return model


# --- Custom-endpoint base URL: strict SSRF validation ---
#
# The server will POST the citizen's chat (and their key, if any)
# to this address, so it must never point at this server, a cloud
# metadata service, or anything non-public:
# - https only (a public endpoint; AURORA's http://localhost
#   defaults are refused — they cannot reach the citizen's
#   machine from Render anyway);
# - no embedded credentials, query string, or fragment;
# - host is a public FQDN or a globally routable IP literal:
#   localhost / *.local / *.internal-style names, single-label
#   intranet names, non-canonical IP forms (0x7f000001,
#   2130706433, 0177.0.0.1) and private/loopback/link-local/
#   reserved IPs are refused, and a hostname must resolve (DNS)
#   only to globally routable addresses;
# - Azure Foundry hosts must end in .services.ai.azure.com or
#   .openai.azure.com;
# - port is 443 or >= 1024 (no probing privileged services);
# - redirects are refused when the call is made (get_llm /
#   Level 1 fallback pass follow_redirects=False clients for
#   custom providers), so a public URL cannot bounce the server
#   to an internal one.
# Residual risk, honestly: DNS is checked at validation time and
# resolved again by the HTTP client, so a hostile DNS answer
# could in theory change between the two (rebinding). Pinning the
# checked IP would break TLS SNI/certificate verification for
# named hosts; the check still stops the practical routes
# (literal internal hosts, names that resolve internal, Azure
# suffix abuse, redirect hops). See docs/BYOK.md.
_AZURE_HOST_SUFFIXES = (".services.ai.azure.com", ".openai.azure.com")
_BLOCKED_HOST_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".intranet",
    ".lan",
    ".home",
    ".corp",
    ".invalid",
    ".test",
    ".example",
)
_HOST_LABEL_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
_NUMERIC_HOST_RE = re.compile(r"^(0x[0-9a-f]+|[0-9.]+)$")


def _resolve_host(host: str) -> list[str]:
    """All IPs a hostname resolves to (mocked in tests)."""
    infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    return sorted({info[4][0] for info in infos})


def _require_public_host(host: str) -> None:
    """Raise ValueError unless host is a public FQDN / global IP."""
    if host == "localhost" or host.endswith(_BLOCKED_HOST_SUFFIXES):
        raise ValueError("invalid user api base url")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        # Covers private, loopback, link-local (incl. cloud
        # metadata 169.254.169.254), multicast, reserved and
        # documentation ranges: only globally routable passes.
        if not ip.is_global:
            raise ValueError("invalid user api base url")
        return
    if _NUMERIC_HOST_RE.match(host):
        # 2130706433 / 0x7f000001 / 0177.0.0.1 style spellings of
        # an IP that ipaddress would not parse canonically.
        raise ValueError("invalid user api base url")
    labels = host.split(".")
    if len(labels) < 2 or len(host) > 253:
        raise ValueError("invalid user api base url")
    if not all(_HOST_LABEL_RE.match(label) for label in labels):
        raise ValueError("invalid user api base url")
    try:
        resolved = _resolve_host(host)
    except (OSError, UnicodeError):
        raise ValueError("invalid user api base url") from None
    if not resolved:
        raise ValueError("invalid user api base url")
    for address in resolved:
        try:
            resolved_ip = ipaddress.ip_address(address)
        except ValueError:
            raise ValueError("invalid user api base url") from None
        if not resolved_ip.is_global:
            raise ValueError("invalid user api base url")


def validate_user_api_base_url(raw: str | None, provider: str) -> str:
    """Validate + normalise X-User-Api-Base-Url for a custom provider.

    Returns the normalised base URL the OpenAI client should use
    (it appends /chat/completions). Raises ValueError, without
    echoing the value, for anything that is not a public https
    endpoint. Normalisations, all documented in docs/BYOK.md:
    trailing slash dropped; a pasted .../chat/completions suffix
    dropped; Azure .../openai/v1/responses (AURORA's form) becomes
    .../openai/v1, and a bare Azure resource host gains
    /openai/v1; a bare Ollama host gains /v1 (Ollama's
    OpenAI-compatible path).
    """
    value = (raw or "").strip()
    if (
        not value
        or len(value) > 500
        or any(ord(ch) <= 0x20 or ord(ch) == 0x7F for ch in value)
        or "\\" in value
    ):
        raise ValueError("invalid user api base url")
    try:
        parsed = urlparse(value)
        port = parsed.port
    except ValueError:
        raise ValueError("invalid user api base url") from None
    if (
        parsed.scheme.lower() != "https"
        or not parsed.netloc
        or "@" in parsed.netloc
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or ";" in parsed.path
        or "%" in parsed.path
        or "//" in parsed.path
    ):
        raise ValueError("invalid user api base url")
    host = (parsed.hostname or "").lower()
    if not host or host.endswith(".") or "_" in host or not host.isascii():
        raise ValueError("invalid user api base url")
    if port is not None and port != 443 and port < 1024:
        raise ValueError("invalid user api base url")
    if provider == "azure_foundry":
        if not host.endswith(_AZURE_HOST_SUFFIXES):
            raise ValueError("invalid user api base url")
        if port is not None and port != 443:
            raise ValueError("invalid user api base url")
    _require_public_host(host)

    path = parsed.path.rstrip("/")
    if path.endswith("/chat/completions"):
        path = path[: -len("/chat/completions")]
    if provider == "azure_foundry":
        if path.endswith("/responses"):
            path = path[: -len("/responses")]
        if path in ("", "/openai"):
            path = "/openai/v1"
    elif provider == "ollama" and not path:
        path = "/v1"

    netloc = f"[{host}]" if ":" in host else host
    if port is not None and port != 443:
        netloc = f"{netloc}:{port}"
    return urlunparse(("https", netloc, path, "", "", ""))


def validate_byok_request(
    key_raw: str | None,
    provider_raw: str | None,
    base_url_raw: str | None = None,
    model_raw: str | None = None,
) -> tuple[str | None, str | None, str | None, str | None]:
    """Validate all BYOK headers together.

    Returns (key, provider, base_url, model); all None means "no
    BYOK — use the server key". Rules:
    - Nothing but a provider name sent = server key (a stray
      provider header alone never changes behaviour, as before).
    - Key without a provider = OpenAI (keys saved by the earlier
      OpenAI-only UI keep working).
    - Fixed providers refuse a user base URL / model outright, so
      a key can only go to that provider's own endpoint.
    - Custom providers require a validated public https base
      URL; Azure also requires a key, OpenAI-compatible and
      Ollama accept no key (the sentinel is bound instead).
    Raises ValueError without echoing any supplied value.
    """
    key = validate_user_api_key(key_raw)
    base_supplied = bool((base_url_raw or "").strip())
    model = validate_user_api_model(model_raw)
    if not key and not base_supplied and not model:
        return None, None, None, None
    provider = _normalise_provider(provider_raw)
    if not provider:
        if base_supplied or model:
            # Endpoint/model with no provider named: refuse rather
            # than guess where the key should go.
            raise ValueError("unknown user api provider")
        provider = "openai"
    if provider not in BYOK_PROVIDERS:
        raise ValueError("unknown user api provider")
    config = BYOK_PROVIDERS[provider]
    if not config["custom"]:
        if base_supplied or model:
            raise ValueError("invalid user api base url")
        return key, provider, None, None
    if not base_supplied:
        raise ValueError("invalid user api base url")
    if config["key_required"] and not key:
        raise ValueError("malformed user api key")
    base_url = validate_user_api_base_url(base_url_raw, provider)
    return key or BYOK_NO_KEY_SENTINEL, provider, base_url, model


def set_user_api_key(
    key: str | None,
    provider: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
):
    """Bind validated BYOK values to this request context.

    Returns the token the caller must pass to reset_user_api_key()
    when the request finishes. A key with no provider means OpenAI
    (keys saved before the provider picker existed). A key-optional
    custom provider with no key binds the no-key sentinel.
    """
    if key and provider is None:
        provider = "openai"
    if not key and provider in BYOK_CUSTOM_PROVIDERS:
        if not BYOK_PROVIDERS[provider]["key_required"]:
            key = BYOK_NO_KEY_SENTINEL
    return (
        _user_api_key.set(key),
        _user_api_provider.set(provider),
        _user_api_base_url.set(base_url),
        _user_api_model.set(model),
    )


def reset_user_api_key(token) -> None:
    variables = (
        _user_api_key,
        _user_api_provider,
        _user_api_base_url,
        _user_api_model,
    )
    for variable, var_token in reversed(list(zip(variables, token))):
        variable.reset(var_token)


def get_user_api_key() -> str | None:
    return _user_api_key.get()


def get_user_api_provider() -> str | None:
    """Canonical BYOK provider id for this request, or None."""
    provider = _user_api_provider.get()
    if provider:
        return provider
    return "openai" if _user_api_key.get() else None


def get_user_api_base_url() -> str | None:
    """Validated custom-endpoint base URL for this request, or None."""
    return _user_api_base_url.get()


def get_user_api_model() -> str | None:
    """Citizen-chosen model for a custom provider, or None."""
    return _user_api_model.get()


def byok_provider_config(
    provider: str | None,
    base_url: str | None = None,
    model: str | None = None,
) -> dict:
    """Effective model/base_url for a provider id (default OpenAI).

    For custom providers the citizen's validated base URL / model
    win; when not passed explicitly they are read from this
    request's contextvars, so existing call sites keep working.
    """
    config = dict(BYOK_PROVIDERS.get(provider or "openai", BYOK_PROVIDERS["openai"]))
    if config["custom"]:
        effective_base = base_url or _user_api_base_url.get()
        effective_model = model or _user_api_model.get()
        if effective_base:
            config["base_url"] = effective_base
        if effective_model:
            config["model"] = effective_model
            config["fallback_model"] = effective_model
    return config


def get_llm(temperature: float = 0, api_key: str | None = None):
    """Return a ChatOpenAI client for a temperature.

    Created on first use, not at import time, so importing the graph
    (and starting the server) works without OPENAI_API_KEY; only an
    actual LLM call fails, with a clear error.

    Key precedence: explicit api_key argument, then the BYOK
    contextvar for this request, then the server OPENAI_API_KEY.
    A user key is never put in the shared cache — that would retain
    one citizen's secret in process memory and could leak it into
    another citizen's request. Fixed providers use the allowlisted
    model/endpoint; custom providers use the citizen's validated
    base URL/model with redirects refused (docs/BYOK.md).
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
        if config["custom"]:
            # A public base URL must not redirect the server (with
            # the citizen's key attached) to an internal address.
            import httpx

            kwargs["http_client"] = httpx.Client(follow_redirects=False, trust_env=False)
            kwargs["http_async_client"] = httpx.AsyncClient(
                follow_redirects=False, trust_env=False
            )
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
