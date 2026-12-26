"""BYOK tests: citizen's own API key, one request only.

Invariants under test (docs/BYOK.md): the key is validated without
echoing it, reaches get_llm() via a request-scoped contextvar, is
never cached/stored/logged/returned, falls back to the server key
when absent, and a rejected personal key neither leaks nor trips
the shared circuit breaker. All keys below are fictional.
"""

import asyncio
import logging
import sys
import types

import pytest
from langchain_core.messages import AIMessage

from agent.logging_config import PIIRedactionFilter
from agent.nodes import utils
from agent.nodes.utils import (
    BYOK_NO_KEY_SENTINEL,
    BYOK_PROVIDERS,
    get_llm,
    get_user_api_base_url,
    get_user_api_key,
    get_user_api_model,
    get_user_api_provider,
    reset_user_api_key,
    set_user_api_key,
    validate_byok_request,
    validate_user_api_base_url,
    validate_user_api_key,
    validate_user_api_model,
    validate_user_api_provider,
)
from agent.tools.pii import redact_pii

FAKE_KEY = "sk-proj-fictionalBYOKkey1234567890abcd"
FAKE_KEY_2 = "sk-fictionalSecondKey0987654321wxyz"
FAKE_GEMINI_KEY = "AIzaFictionalGeminiKey1234567890abcd"
FAKE_CLAUDE_KEY = "sk-ant-fictionalClaudeKey1234567890"
FAKE_OPENROUTER_KEY = "sk-or-fictionalOpenRouterKey123456"


@pytest.fixture
def fake_chat_openai(monkeypatch):
    """Stub langchain_openai so get_llm never touches the network."""
    instances = []

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            instances.append(self)

    module = types.ModuleType("langchain_openai")
    module.ChatOpenAI = FakeChatOpenAI
    monkeypatch.setitem(sys.modules, "langchain_openai", module)
    monkeypatch.setattr(utils, "_llm_cache", {})
    return instances


# --- Header validation ---


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_absent_key_means_server_key(raw):
    assert validate_user_api_key(raw) is None


def test_valid_keys_accepted():
    assert validate_user_api_key(FAKE_KEY) == FAKE_KEY
    assert validate_user_api_key(f"  {FAKE_KEY}  ") == FAKE_KEY
    assert validate_user_api_key("a" * 10) == "a" * 10
    assert validate_user_api_key("a" * 300) == "a" * 300


@pytest.mark.parametrize(
    "raw",
    [
        "short",
        "a" * 301,
        "sk-proj-has space in it12345",
        "sk-proj-quote'injection123",
        'sk-proj-dquote"injection12',
        "sk-proj-semi;colon1234567",
        "sk-proj-new\nline123456789",
        "-starts-with-dash-1234567",
    ],
)
def test_malformed_keys_rejected_without_echo(raw):
    with pytest.raises(ValueError) as excinfo:
        validate_user_api_key(raw)
    assert raw.strip() not in str(excinfo.value)


# --- get_llm key precedence and no-cache rule ---


def test_byok_key_reaches_llm_and_is_never_cached(fake_chat_openai):
    token = set_user_api_key(FAKE_KEY)
    try:
        first = get_llm(temperature=0)
        second = get_llm(temperature=0)
    finally:
        reset_user_api_key(token)
    assert first.kwargs["api_key"] == FAKE_KEY
    assert first.kwargs["model"] == "gpt-4o"
    # Fresh client per call; nothing retained in the shared cache.
    assert first is not second
    assert utils._llm_cache == {}


def test_explicit_api_key_wins_over_contextvar(fake_chat_openai):
    token = set_user_api_key(FAKE_KEY)
    try:
        client = get_llm(api_key=FAKE_KEY_2)
    finally:
        reset_user_api_key(token)
    assert client.kwargs["api_key"] == FAKE_KEY_2


def test_server_key_fallback_is_cached_without_user_key(
    fake_chat_openai, monkeypatch
):
    monkeypatch.setenv("OPENAI_API_KEY", "server-side-fictional-key")
    assert get_user_api_key() is None
    first = get_llm(temperature=0.7)
    second = get_llm(temperature=0.7)
    assert first is second
    assert "api_key" not in first.kwargs


def test_no_key_anywhere_is_a_clear_error(fake_chat_openai, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY is not set"):
        get_llm()


def test_byok_works_even_without_server_key(fake_chat_openai, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    token = set_user_api_key(FAKE_KEY)
    try:
        assert get_llm().kwargs["api_key"] == FAKE_KEY
    finally:
        reset_user_api_key(token)


# --- Context isolation ---


def test_contextvar_isolated_between_concurrent_requests():
    async def worker(key):
        token = set_user_api_key(key)
        try:
            await asyncio.sleep(0.01)
            return get_user_api_key()
        finally:
            reset_user_api_key(token)

    async def run():
        return await asyncio.gather(worker(FAKE_KEY), worker(FAKE_KEY_2))

    assert asyncio.run(run()) == [FAKE_KEY, FAKE_KEY_2]
    assert get_user_api_key() is None


def test_contextvar_reaches_sync_langgraph_node():
    """Graph nodes are sync defs; ainvoke runs them in an executor."""
    from typing import TypedDict

    from langgraph.graph import END, START, StateGraph

    class State(TypedDict):
        seen: str

    def node(state):
        return {"seen": get_user_api_key() or "NONE"}

    builder = StateGraph(State)
    builder.add_node("n", node)
    builder.add_edge(START, "n")
    builder.add_edge("n", END)
    graph = builder.compile()

    async def run():
        token = set_user_api_key(FAKE_KEY)
        try:
            return (await graph.ainvoke({"seen": ""}))["seen"]
        finally:
            reset_user_api_key(token)

    assert asyncio.run(run()) == FAKE_KEY


# --- Log redaction ---


@pytest.mark.parametrize(
    "text",
    [
        f"provider error for {FAKE_KEY} retry",
        f"key sk-ant-fictional1234567890 rejected",
        f"X-User-Api-Key: {FAKE_KEY}",
        f"x-user-api-key={FAKE_KEY}",
        f"api_key={FAKE_KEY}",
        f"Authorization: Bearer {FAKE_KEY}",
    ],
)
def test_api_keys_redacted_from_text(text):
    redacted = redact_pii(text)
    assert FAKE_KEY not in redacted
    assert "fictional" not in redacted
    assert "****" in redacted


def test_redaction_keeps_labels_and_normal_text():
    assert redact_pii(f"X-User-Api-Key: {FAKE_KEY}") == "X-User-Api-Key: ****"
    assert redact_pii("OPENAI_API_KEY is not set") == "OPENAI_API_KEY is not set"
    assert redact_pii("Agent started session") == "Agent started session"


def test_logging_filter_redacts_key_in_message_and_args():
    record = logging.LogRecord(
        name="test", level=logging.ERROR, pathname="", lineno=0,
        msg="failed with %s", args=(FAKE_KEY,), exc_info=None,
    )
    PIIRedactionFilter().filter(record)
    assert FAKE_KEY not in record.getMessage()


# --- Endpoint behaviour ---


class _FakeGraph:
    def __init__(self, error=None):
        self.seen_key = "not-called"
        self.seen_provider = "not-called"
        self.seen_base_url = "not-called"
        self.seen_model = "not-called"
        self.error = error

    async def ainvoke(self, graph_input):
        self.seen_key = get_user_api_key()
        self.seen_provider = get_user_api_provider()
        self.seen_base_url = get_user_api_base_url()
        self.seen_model = get_user_api_model()
        if self.error is not None:
            raise self.error
        return {"messages": [AIMessage(content="Namaste, jawab taiyaar hai.")]}


@pytest.fixture
def chat_client(monkeypatch):
    from fastapi.testclient import TestClient

    import agent.server as srv

    srv._cb_failures = 0
    srv._cb_opened_at = None
    graph = _FakeGraph()
    monkeypatch.setattr(srv, "_compiled_graph", graph)
    # Custom-endpoint validation resolves DNS; tests never touch
    # the real resolver. 93.184.216.34 is a public address.
    monkeypatch.setattr(utils, "_resolve_host", lambda host: ["93.184.216.34"])
    return TestClient(srv.app), srv, graph


def _post(client, headers=None):
    return client.post(
        "/v1/chat/completions",
        json={
            "messages": [{"role": "user", "content": "Namaste"}],
            "stream": True,
            "elevenlabs_extra_body": {"language": "en"},
        },
        headers=headers or {},
    )


def test_endpoint_uses_header_key_for_this_request_only(chat_client):
    client, _srv, graph = chat_client
    response = _post(client, {"X-User-Api-Key": FAKE_KEY})
    assert response.status_code == 200
    assert graph.seen_key == FAKE_KEY
    assert FAKE_KEY not in response.text
    # Context cleared after the stream finished.
    assert get_user_api_key() is None


def test_endpoint_without_header_uses_server_key(chat_client):
    client, _srv, graph = chat_client
    response = _post(client)
    assert response.status_code == 200
    assert graph.seen_key is None


def test_endpoint_rejects_malformed_key_without_echo(chat_client):
    client, _srv, graph = chat_client
    bad = "bad key with spaces 123456"
    response = _post(client, {"X-User-Api-Key": bad})
    assert response.status_code == 422
    assert "API key" in response.json()["detail"]
    assert bad not in response.text
    assert graph.seen_key == "not-called"


def test_rejected_personal_key_is_plain_and_spares_circuit_breaker(
    chat_client, monkeypatch
):
    client, srv, _graph = chat_client

    class AuthError(Exception):
        status_code = 401

    monkeypatch.setattr(
        srv, "_compiled_graph", _FakeGraph(error=AuthError("Incorrect API key"))
    )
    response = _post(client, {"X-User-Api-Key": FAKE_KEY})
    assert response.status_code == 200
    assert "Your API key was not accepted" in response.text
    assert FAKE_KEY not in response.text
    assert srv._cb_failures == 0


def test_server_key_failure_still_counts_toward_circuit_breaker(
    chat_client, monkeypatch
):
    client, srv, _graph = chat_client
    monkeypatch.setattr(
        srv, "_compiled_graph", _FakeGraph(error=RuntimeError("boom"))
    )
    response = _post(client)
    assert response.status_code == 200
    assert "Something went wrong" in response.text
    assert srv._cb_failures == 1
    srv._cb_failures = 0


# --- Multi-provider BYOK (OpenAI / Gemini / Claude / OpenRouter) ---


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, "openai"),  # key saved by the old OpenAI-only UI
        ("", "openai"),
        ("openai", "openai"),
        ("gemini", "gemini"),
        ("google", "gemini"),
        ("anthropic", "anthropic"),
        ("Claude", "anthropic"),
        ("openrouter", "openrouter"),
    ],
)
def test_provider_validation(raw, expected):
    assert validate_user_api_provider(raw, has_key=True) == expected


def test_provider_without_key_is_ignored():
    assert validate_user_api_provider("gemini", has_key=False) is None
    assert validate_user_api_provider("nonsense", has_key=False) is None


def test_unknown_provider_rejected_without_echo():
    with pytest.raises(ValueError) as excinfo:
        validate_user_api_provider("evil-provider", has_key=True)
    assert "evil-provider" not in str(excinfo.value)


@pytest.mark.parametrize(
    "provider,key",
    [
        ("openai", FAKE_KEY),
        ("gemini", FAKE_GEMINI_KEY),
        ("anthropic", FAKE_CLAUDE_KEY),
        ("openrouter", FAKE_OPENROUTER_KEY),
    ],
)
def test_each_provider_routes_to_its_allowlisted_endpoint(
    fake_chat_openai, provider, key
):
    token = set_user_api_key(key, provider)
    try:
        client = get_llm(temperature=0)
        assert get_user_api_provider() == provider
    finally:
        reset_user_api_key(token)
    config = BYOK_PROVIDERS[provider]
    assert client.kwargs["api_key"] == key
    assert client.kwargs["model"] == config["model"]
    if config["base_url"]:
        assert client.kwargs["base_url"] == config["base_url"]
    else:
        assert "base_url" not in client.kwargs
    assert utils._llm_cache == {}
    assert get_user_api_provider() is None


def test_key_without_provider_still_means_openai(fake_chat_openai):
    token = set_user_api_key(FAKE_KEY)
    try:
        assert get_user_api_provider() == "openai"
        assert get_llm().kwargs["model"] == "gpt-4o"
    finally:
        reset_user_api_key(token)


def test_gemini_key_redacted_from_text():
    redacted = redact_pii(f"provider error for {FAKE_GEMINI_KEY} retry")
    assert FAKE_GEMINI_KEY not in redacted
    assert "Fictional" not in redacted


def test_endpoint_passes_provider_for_this_request_only(chat_client):
    client, _srv, graph = chat_client
    response = _post(
        client,
        {"X-User-Api-Key": FAKE_GEMINI_KEY, "X-User-Api-Provider": "gemini"},
    )
    assert response.status_code == 200
    assert graph.seen_key == FAKE_GEMINI_KEY
    assert graph.seen_provider == "gemini"
    assert FAKE_GEMINI_KEY not in response.text
    assert get_user_api_key() is None
    assert get_user_api_provider() is None


def test_endpoint_key_without_provider_defaults_openai(chat_client):
    client, _srv, graph = chat_client
    response = _post(client, {"X-User-Api-Key": FAKE_KEY})
    assert response.status_code == 200
    assert graph.seen_provider == "openai"


def test_endpoint_rejects_unknown_provider_without_echo(chat_client):
    client, _srv, graph = chat_client
    response = _post(
        client,
        {"X-User-Api-Key": FAKE_KEY, "X-User-Api-Provider": "evil-provider"},
    )
    assert response.status_code == 422
    assert "API key" in response.json()["detail"]
    assert "evil-provider" not in response.text
    assert FAKE_KEY not in response.text
    assert graph.seen_key == "not-called"


def test_gemini_style_rejected_key_spares_circuit_breaker(
    chat_client, monkeypatch
):
    client, srv, _graph = chat_client
    monkeypatch.setattr(
        srv,
        "_compiled_graph",
        _FakeGraph(error=RuntimeError("API key not valid. Please pass a valid API key.")),
    )
    response = _post(
        client,
        {"X-User-Api-Key": FAKE_GEMINI_KEY, "X-User-Api-Provider": "gemini"},
    )
    assert response.status_code == 200
    assert "Your API key was not accepted" in response.text
    assert FAKE_GEMINI_KEY not in response.text
    assert srv._cb_failures == 0


# --- All AURORA-feasible providers (DeepSeek / Groq / custom) ---

FAKE_DEEPSEEK_KEY = "sk-fictionalDeepSeekKey1234567890ab"
FAKE_GROQ_KEY = "gsk_fictionalGroqKey1234567890abcd"
FAKE_AZURE_KEY = "fictionalAzureKey1234567890abcdef"


@pytest.fixture
def public_dns(monkeypatch):
    monkeypatch.setattr(utils, "_resolve_host", lambda host: ["93.184.216.34"])


def test_provider_registry_matches_aurora_defaults():
    expected = {
        "openai": ("gpt-4o", None),
        "gemini": (
            "gemini-3-flash-preview",
            "https://generativelanguage.googleapis.com/v1beta/openai/",
        ),
        "anthropic": ("claude-haiku-4-5-20251001", "https://api.anthropic.com/v1/"),
        "openrouter": ("deepseek/deepseek-chat", "https://openrouter.ai/api/v1"),
        "deepseek": ("deepseek-chat", "https://api.deepseek.com"),
        "groq": ("llama-3.3-70b-versatile", "https://api.groq.com/openai/v1"),
        "azure_foundry": ("mistral-large-latest", None),
        "openai_compatible": ("custom-model", None),
        "ollama": ("gemma3:4b", None),
    }
    assert set(BYOK_PROVIDERS) == set(expected)
    for provider, (model, base_url) in expected.items():
        assert BYOK_PROVIDERS[provider]["model"] == model
        assert BYOK_PROVIDERS[provider]["base_url"] == base_url
    assert BYOK_PROVIDERS["azure_foundry"]["key_required"] is True
    assert BYOK_PROVIDERS["openai_compatible"]["key_required"] is False
    assert BYOK_PROVIDERS["ollama"]["key_required"] is False


@pytest.mark.parametrize(
    "provider,key,model,base_url",
    [
        ("deepseek", FAKE_DEEPSEEK_KEY, "deepseek-chat", "https://api.deepseek.com"),
        (
            "groq",
            FAKE_GROQ_KEY,
            "llama-3.3-70b-versatile",
            "https://api.groq.com/openai/v1",
        ),
    ],
)
def test_deepseek_and_groq_route_to_fixed_endpoints(
    fake_chat_openai, provider, key, model, base_url
):
    token = set_user_api_key(key, provider)
    try:
        client = get_llm(temperature=0)
    finally:
        reset_user_api_key(token)
    assert client.kwargs["api_key"] == key
    assert client.kwargs["model"] == model
    assert client.kwargs["base_url"] == base_url
    # Fixed endpoints keep the client's default redirect behaviour;
    # only citizen-supplied endpoints get no-redirect clients.
    assert "http_client" not in client.kwargs
    assert utils._llm_cache == {}


def test_groq_key_redacted_from_text():
    redacted = redact_pii(f"provider error for {FAKE_GROQ_KEY} retry")
    assert FAKE_GROQ_KEY not in redacted
    assert "fictional" not in redacted


# --- Custom-endpoint request validation ---


def test_byok_request_nothing_or_provider_alone_means_server_key():
    assert validate_byok_request(None, None) == (None, None, None, None)
    assert validate_byok_request(None, "ollama") == (None, None, None, None)
    assert validate_byok_request(None, "nonsense") == (None, None, None, None)
    assert validate_byok_request(FAKE_KEY, None) == (FAKE_KEY, "openai", None, None)


def test_byok_request_custom_providers(public_dns):
    # Azure: key required, AURORA's /responses form normalised.
    assert validate_byok_request(
        FAKE_AZURE_KEY,
        "azure_foundry",
        "https://myres.services.ai.azure.com/openai/v1/responses",
        None,
    ) == (
        FAKE_AZURE_KEY,
        "azure_foundry",
        "https://myres.services.ai.azure.com/openai/v1",
        None,
    )
    # Ollama / OpenAI-compatible: key optional, sentinel bound.
    key, provider, base_url, model = validate_byok_request(
        None, "ollama", "https://ollama.example.com", "gemma3:4b"
    )
    assert (key, provider, base_url, model) == (
        BYOK_NO_KEY_SENTINEL,
        "ollama",
        "https://ollama.example.com/v1",
        "gemma3:4b",
    )
    key, provider, base_url, model = validate_byok_request(
        None, "openai_compatible", "https://gw.example.com/v1", "my-model"
    )
    assert key == BYOK_NO_KEY_SENTINEL
    assert (provider, base_url, model) == (
        "openai_compatible",
        "https://gw.example.com/v1",
        "my-model",
    )


@pytest.mark.parametrize(
    "key,provider,base_url,model",
    [
        # Azure without a key.
        (None, "azure_foundry", "https://myres.services.ai.azure.com/openai/v1", None),
        # Custom provider with a key/model but no endpoint.
        (FAKE_AZURE_KEY, "azure_foundry", None, None),
        (None, "ollama", None, "gemma3:4b"),
        # Fixed provider must refuse a citizen endpoint/model, so
        # the key can only go to that provider's own endpoint.
        (FAKE_KEY, "openai", "https://gw.example.com/v1", None),
        (FAKE_DEEPSEEK_KEY, "deepseek", None, "deepseek-reasoner"),
        # Endpoint/model with no provider named.
        (None, None, "https://gw.example.com/v1", None),
        (FAKE_KEY, None, None, "gpt-4o"),
        # Unknown provider with something at stake.
        (FAKE_KEY, "claude_cli", None, None),
        (FAKE_KEY, "chatgpt", None, None),
        (FAKE_KEY, "agent", None, None),
    ],
)
def test_byok_request_refusals(public_dns, key, provider, base_url, model):
    with pytest.raises(ValueError):
        validate_byok_request(key, provider, base_url, model)


# --- Base URL SSRF validation ---


@pytest.mark.parametrize(
    "provider,raw,expected",
    [
        (
            "azure_foundry",
            "https://myres.services.ai.azure.com/openai/v1/responses",
            "https://myres.services.ai.azure.com/openai/v1",
        ),
        (
            "azure_foundry",
            "https://myres.openai.azure.com",
            "https://myres.openai.azure.com/openai/v1",
        ),
        (
            "azure_foundry",
            "https://myres.services.ai.azure.com/openai/v1/",
            "https://myres.services.ai.azure.com/openai/v1",
        ),
        ("ollama", "https://ollama.example.com", "https://ollama.example.com/v1"),
        ("ollama", "https://ollama.example.com/v1", "https://ollama.example.com/v1"),
        (
            "ollama",
            "https://ollama.example.com:8443/v1/chat/completions",
            "https://ollama.example.com:8443/v1",
        ),
        (
            "openai_compatible",
            "https://gw.example.com:8443/v1/",
            "https://gw.example.com:8443/v1",
        ),
        ("openai_compatible", "https://8.8.8.8/v1", "https://8.8.8.8/v1"),
        (
            "openai_compatible",
            "https://[2606:4700:4700::1111]/v1",
            "https://[2606:4700:4700::1111]/v1",
        ),
    ],
)
def test_base_url_accepted_and_normalised(public_dns, provider, raw, expected):
    assert validate_user_api_base_url(raw, provider) == expected


@pytest.mark.parametrize(
    "provider,raw",
    [
        # AURORA's localhost defaults cannot work from Render and
        # are refused, in every spelling.
        ("ollama", "http://localhost:11434"),
        ("ollama", "https://localhost:11434/v1"),
        ("openai_compatible", "http://localhost:8080/v1"),
        ("ollama", "https://127.0.0.1:11434/v1"),
        ("ollama", "https://[::1]/v1"),
        ("openai_compatible", "https://2130706433/v1"),
        ("openai_compatible", "https://0x7f000001/v1"),
        ("openai_compatible", "https://0177.0.0.1/v1"),
        # Private / link-local / metadata / reserved.
        ("openai_compatible", "https://10.0.0.5/v1"),
        ("openai_compatible", "https://172.16.0.5/v1"),
        ("openai_compatible", "https://192.168.1.5/v1"),
        ("openai_compatible", "https://169.254.169.254/latest/meta-data"),
        ("openai_compatible", "https://[fe80::1]/v1"),
        ("openai_compatible", "https://[fd00::1]/v1"),
        ("openai_compatible", "https://192.0.2.10/v1"),
        # Plain http, credentials, query, fragment.
        ("openai_compatible", "http://gw.example.com/v1"),
        ("openai_compatible", "https://user:pass@gw.example.com/v1"),
        ("openai_compatible", "https://gw.example.com/v1?api-version=1"),
        ("openai_compatible", "https://gw.example.com/v1#frag"),
        # Intranet names and odd spellings.
        ("openai_compatible", "https://intranet/v1"),
        ("openai_compatible", "https://host.internal/v1"),
        ("openai_compatible", "https://host.local/v1"),
        ("openai_compatible", "https://gw.example.com./v1"),
        ("openai_compatible", "https://gw_example.com/v1"),
        # Privileged ports other than 443.
        ("openai_compatible", "https://gw.example.com:22/v1"),
        # Azure host must really be Azure.
        ("azure_foundry", "https://gw.example.com/openai/v1"),
        ("azure_foundry", "https://myres.services.ai.azure.com.evil.com/openai/v1"),
        ("azure_foundry", "https://evilservices.ai.azure.com.evil.com/openai/v1"),
        ("azure_foundry", "https://myres.services.ai.azure.com:8443/openai/v1"),
        ("azure_foundry", "https://services.ai.azure.com/openai/v1"),
    ],
)
def test_base_url_refused_without_echo(public_dns, provider, raw):
    with pytest.raises(ValueError) as excinfo:
        validate_user_api_base_url(raw, provider)
    assert raw not in str(excinfo.value)


def test_base_url_hostname_resolving_private_is_refused(monkeypatch):
    monkeypatch.setattr(utils, "_resolve_host", lambda host: ["10.0.0.5"])
    with pytest.raises(ValueError):
        validate_user_api_base_url("https://gw.example.com/v1", "openai_compatible")


def test_base_url_unresolvable_hostname_is_refused(monkeypatch):
    def boom(host):
        raise OSError("no such host")

    monkeypatch.setattr(utils, "_resolve_host", boom)
    with pytest.raises(ValueError):
        validate_user_api_base_url("https://gw.example.com/v1", "openai_compatible")


@pytest.mark.parametrize(
    "raw,expected",
    [
        (None, None),
        ("", None),
        ("gemma3:4b", "gemma3:4b"),
        ("mistral-large-latest", "mistral-large-latest"),
        ("custom-model", "custom-model"),
        ("vendor/model-1.2", "vendor/model-1.2"),
        ("a" * 128, "a" * 128),
    ],
)
def test_model_validation_accepts(raw, expected):
    assert validate_user_api_model(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "has space",
        "quote'injection",
        'dquote"injection',
        "../traversal",
        "model:",
        "model/",
        "a" * 129,
        "-starts-with-dash",
        "semi;colon",
    ],
)
def test_model_validation_refuses_without_echo(raw):
    with pytest.raises(ValueError) as excinfo:
        validate_user_api_model(raw)
    assert raw not in str(excinfo.value)


# --- Custom providers through get_llm ---


def test_ollama_without_key_uses_sentinel_and_no_redirects(fake_chat_openai):
    token = set_user_api_key(None, "ollama", "https://ollama.example.com/v1", None)
    try:
        client = get_llm(temperature=0)
        assert get_user_api_provider() == "ollama"
        assert get_user_api_base_url() == "https://ollama.example.com/v1"
    finally:
        reset_user_api_key(token)
    assert client.kwargs["api_key"] == BYOK_NO_KEY_SENTINEL
    assert client.kwargs["model"] == "gemma3:4b"  # AURORA default
    assert client.kwargs["base_url"] == "https://ollama.example.com/v1"
    assert client.kwargs["http_client"].follow_redirects is False
    assert client.kwargs["http_async_client"].follow_redirects is False
    assert utils._llm_cache == {}
    assert get_user_api_provider() is None
    assert get_user_api_base_url() is None


def test_azure_with_key_and_citizen_model(fake_chat_openai):
    token = set_user_api_key(
        FAKE_AZURE_KEY,
        "azure_foundry",
        "https://myres.services.ai.azure.com/openai/v1",
        "my-deployment-1",
    )
    try:
        client = get_llm(temperature=0)
    finally:
        reset_user_api_key(token)
    assert client.kwargs["api_key"] == FAKE_AZURE_KEY
    assert client.kwargs["model"] == "my-deployment-1"
    assert client.kwargs["base_url"] == "https://myres.services.ai.azure.com/openai/v1"
    assert client.kwargs["http_client"].follow_redirects is False


# --- Endpoint behaviour for the new providers ---


def test_endpoint_deepseek_and_groq(chat_client):
    client, _srv, graph = chat_client
    response = _post(
        client,
        {"X-User-Api-Key": FAKE_DEEPSEEK_KEY, "X-User-Api-Provider": "deepseek"},
    )
    assert response.status_code == 200
    assert graph.seen_provider == "deepseek"
    response = _post(
        client, {"X-User-Api-Key": FAKE_GROQ_KEY, "X-User-Api-Provider": "groq"}
    )
    assert response.status_code == 200
    assert graph.seen_provider == "groq"
    assert FAKE_GROQ_KEY not in response.text


def test_endpoint_ollama_without_key(chat_client):
    client, _srv, graph = chat_client
    response = _post(
        client,
        {
            "X-User-Api-Provider": "ollama",
            "X-User-Api-Base-Url": "https://ollama.example.com",
            "X-User-Api-Model": "gemma3:4b",
        },
    )
    assert response.status_code == 200
    assert graph.seen_provider == "ollama"
    assert graph.seen_key == BYOK_NO_KEY_SENTINEL
    assert graph.seen_base_url == "https://ollama.example.com/v1"
    assert graph.seen_model == "gemma3:4b"
    # Context cleared after the stream finished.
    assert get_user_api_provider() is None
    assert get_user_api_base_url() is None
    assert get_user_api_model() is None


def test_endpoint_azure_with_key_endpoint_and_model(chat_client):
    client, _srv, graph = chat_client
    response = _post(
        client,
        {
            "X-User-Api-Key": FAKE_AZURE_KEY,
            "X-User-Api-Provider": "azure_foundry",
            "X-User-Api-Base-Url": "https://myres.services.ai.azure.com/openai/v1/responses",
        },
    )
    assert response.status_code == 200
    assert graph.seen_provider == "azure_foundry"
    assert graph.seen_base_url == "https://myres.services.ai.azure.com/openai/v1"
    assert graph.seen_model is None  # default mistral-large-latest applies
    assert FAKE_AZURE_KEY not in response.text


@pytest.mark.parametrize(
    "headers",
    [
        # Azure endpoint without its required key.
        {
            "X-User-Api-Provider": "azure_foundry",
            "X-User-Api-Base-Url": "https://myres.services.ai.azure.com/openai/v1",
        },
        # Localhost endpoint (AURORA's local default) from Render.
        {
            "X-User-Api-Provider": "ollama",
            "X-User-Api-Base-Url": "http://localhost:11434",
        },
        # Fixed provider with a citizen endpoint.
        {
            "X-User-Api-Key": FAKE_KEY,
            "X-User-Api-Provider": "openai",
            "X-User-Api-Base-Url": "https://gw.example.com/v1",
        },
        # Endpoint with no provider named.
        {"X-User-Api-Base-Url": "https://gw.example.com/v1"},
        # Malformed model.
        {
            "X-User-Api-Provider": "ollama",
            "X-User-Api-Base-Url": "https://ollama.example.com/v1",
            "X-User-Api-Model": "bad model!",
        },
    ],
)
def test_endpoint_rejects_bad_custom_byok_without_echo(chat_client, headers):
    client, _srv, graph = chat_client
    response = _post(client, headers)
    assert response.status_code == 422
    assert "API key" in response.json()["detail"]
    for value in headers.values():
        assert value not in response.text
    assert graph.seen_key == "not-called"


def test_cors_preflight_allows_byok_headers(chat_client):
    client, _srv, _graph = chat_client
    response = client.options(
        "/v1/chat/completions",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "content-type,x-user-api-key,x-user-api-provider,"
                "x-user-api-base-url,x-user-api-model"
            ),
        },
    )
    assert response.status_code == 200
    allowed = response.headers["access-control-allow-headers"].lower()
    for header in (
        "x-user-api-key",
        "x-user-api-provider",
        "x-user-api-base-url",
        "x-user-api-model",
    ):
        assert header in allowed
