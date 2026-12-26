"""
Cycle 9 authorisation tests (BUG-22 / BUG-24).

Citizen_id service endpoints: trusted-secret header required when
TRUSTED_CLIENT_SECRET is set; explicit demo mode only when unset;
otherwise fail closed. Public catalog/slots stay open. Erasure
ignores demo mode. Twilio webhook signature validation per Twilio's
documented HMAC-SHA1 scheme.
"""

import base64
import hashlib
import hmac

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.models import get_db
from api.server import app
from api.twilio_webhook import router as twilio_router
from tests.conftest import override_get_db

client = TestClient(app)
SECRET = "test-only-secret"
HEADER = {"x-sevasarthi-trusted": SECRET}

GATED_CALLS = [
    ("get", "/applications/2024-IN-0001", {}),
    ("get", "/applications", {"params": {"citizen_id": 1}}),
    ("get", "/appointments/1", {}),
    ("get", "/documents/1", {}),
    ("post", "/appointments", {"json": {"citizen_id": 1, "service_type": "passport", "preferred_date": ""}}),
    ("post", "/documents/request", {"json": {"citizen_id": 1, "document_type": "general"}}),
    ("delete", "/appointments/99999", {}),
]


def _call(method, path, kwargs, headers=None):
    return getattr(client, method)(path, headers=headers or {}, **kwargs)


class TestCitizenEndpointGate:
    def test_secret_set_no_header_forbidden(self, monkeypatch):
        monkeypatch.setenv("TRUSTED_CLIENT_SECRET", SECRET)
        monkeypatch.delenv("SEVASARTHI_DEMO_MODE", raising=False)
        for method, path, kwargs in GATED_CALLS:
            assert _call(method, path, kwargs).status_code == 403, path

    def test_secret_set_wrong_header_forbidden(self, monkeypatch):
        monkeypatch.setenv("TRUSTED_CLIENT_SECRET", SECRET)
        r = client.get("/applications", params={"citizen_id": 1},
                       headers={"x-sevasarthi-trusted": "wrong"})
        assert r.status_code == 403

    def test_secret_set_correct_header_allowed(self, monkeypatch):
        monkeypatch.setenv("TRUSTED_CLIENT_SECRET", SECRET)
        monkeypatch.delenv("SEVASARTHI_DEMO_MODE", raising=False)
        r = client.get("/applications", params={"citizen_id": 1}, headers=HEADER)
        assert r.status_code == 200
        assert len(r.json()) == 2

    def test_no_secret_no_demo_fail_closed(self, monkeypatch):
        monkeypatch.delenv("TRUSTED_CLIENT_SECRET", raising=False)
        monkeypatch.delenv("SEVASARTHI_DEMO_MODE", raising=False)
        assert client.get("/applications", params={"citizen_id": 1}).status_code == 403

    def test_no_secret_explicit_demo_allowed(self, monkeypatch):
        monkeypatch.delenv("TRUSTED_CLIENT_SECRET", raising=False)
        monkeypatch.setenv("SEVASARTHI_DEMO_MODE", "true")
        assert client.get("/applications", params={"citizen_id": 1}).status_code == 200

    def test_demo_mode_never_authorises_erasure(self, monkeypatch):
        monkeypatch.delenv("TRUSTED_CLIENT_SECRET", raising=False)
        monkeypatch.setenv("SEVASARTHI_DEMO_MODE", "true")
        assert client.delete("/citizens/1").status_code == 403

    def test_public_catalog_and_slots_stay_open_when_locked(self, monkeypatch):
        monkeypatch.setenv("TRUSTED_CLIENT_SECRET", SECRET)
        monkeypatch.delenv("SEVASARTHI_DEMO_MODE", raising=False)
        assert client.get("/services").status_code == 200
        assert client.get("/appointments/slots/passport").status_code == 200

    def test_node_trusted_headers(self, monkeypatch):
        from agent.nodes.utils import trusted_headers

        monkeypatch.setenv("TRUSTED_CLIENT_SECRET", SECRET)
        assert trusted_headers() == {"X-SevaSarthi-Trusted": SECRET}
        monkeypatch.delenv("TRUSTED_CLIENT_SECRET", raising=False)
        assert trusted_headers() == {}


# --- Twilio webhook ---

_twilio_app = FastAPI()
_twilio_app.include_router(twilio_router)
_twilio_app.dependency_overrides[get_db] = override_get_db
twilio_client = TestClient(_twilio_app)

PAYLOAD = {
    "caller_id": "+919876500001",  # Arun in conftest seed
    "agent_id": "agent-1",
    "called_number": "+911100000000",
    "call_sid": "CA-test",
}
TOKEN = "test-twilio-token"


def _sign(url, params, token=TOKEN):
    payload = url + "".join(f"{k}{params[k]}" for k in sorted(params))
    digest = hmac.new(token.encode(), payload.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


class TestTwilioSignature:
    def test_valid_signature_known_caller(self, monkeypatch):
        monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
        monkeypatch.setenv("TWILIO_REQUIRE_SIGNATURE", "true")
        monkeypatch.delenv("TWILIO_WEBHOOK_URL", raising=False)
        sig = _sign("http://testserver/twilio/inbound", PAYLOAD)
        r = twilio_client.post("/twilio/inbound", json=PAYLOAD,
                               headers={"x-twilio-signature": sig})
        assert r.status_code == 200
        assert r.json()["dynamic_variables"]["caller_known"] == "true"

    def test_invalid_signature_rejected(self, monkeypatch):
        monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
        monkeypatch.delenv("TWILIO_REQUIRE_SIGNATURE", raising=False)
        r = twilio_client.post("/twilio/inbound", json=PAYLOAD,
                               headers={"x-twilio-signature": "bogus"})
        assert r.status_code == 403

    def test_require_signature_missing_signature_403(self, monkeypatch):
        monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
        monkeypatch.setenv("TWILIO_REQUIRE_SIGNATURE", "true")
        assert twilio_client.post("/twilio/inbound", json=PAYLOAD).status_code == 403

    def test_require_signature_missing_token_403(self, monkeypatch):
        monkeypatch.delenv("TWILIO_AUTH_TOKEN", raising=False)
        monkeypatch.setenv("TWILIO_REQUIRE_SIGNATURE", "true")
        assert twilio_client.post("/twilio/inbound", json=PAYLOAD).status_code == 403

    def test_no_token_no_require_keeps_demo_behaviour(self, monkeypatch):
        monkeypatch.delenv("TWILIO_AUTH_TOKEN", raising=False)
        monkeypatch.delenv("TWILIO_REQUIRE_SIGNATURE", raising=False)
        r = twilio_client.post("/twilio/inbound", json={**PAYLOAD, "caller_id": "+910000000000"})
        assert r.status_code == 200
        assert r.json()["dynamic_variables"]["caller_known"] == "false"
