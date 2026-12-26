"""
Tests for handoff and guest mode endpoints.

# Author: Praveen Kumar Jayswal — Hindi/English handoff tests
"""

# Author: Praveen Kumar Jayswal — handoff rewrite

import pytest
from fastapi.testclient import TestClient

from api.models import AuthAuditLog
from api.server import app
from tests.conftest import TestSession


client = TestClient(app)


class TestHandoff:
    """Test human handoff endpoint."""

    # Author: Praveen Kumar Jayswal — handoff flows

    def test_auth_failure_handoff(self):
        r = client.post("/handoff", json={
            "session_id": "h1",
            "reason": "auth_failure",
            "auth_attempts": 3,
            "language": "hi",
        })
        data = r.json()
        # Honest demo contract (cycle 13): no operator queue exists,
        # so no transfer claim and no invented queue position.
        assert data["transferred"] is False
        assert data["queue_position"] is None
        assert "ऑपरेटर" in data["message"]

    def test_caller_request_handoff(self):
        r = client.post("/handoff", json={
            "session_id": "h2",
            "reason": "caller_request",
            "language": "hi",
        })
        assert r.json()["transferred"] is False

    def test_handoff_english(self):
        r = client.post("/handoff", json={
            "session_id": "h3",
            "reason": "out_of_scope",
            "language": "en",
        })
        data = r.json()
        assert "recorded" in data["message"].lower()
        assert "queue" in data["message"].lower()

    def test_handoff_logged_in_audit(self):
        client.post("/handoff", json={
            "session_id": "h4",
            "reason": "frustration",
            "auth_attempts": 2,
            "language": "hi",
        })
        db = TestSession()
        log = db.query(AuthAuditLog).filter(AuthAuditLog.session_id == "h4").first()
        assert log is not None
        assert log.method == "handoff"
        assert log.result == "transferred"
        assert log.failure_reason == "frustration"
        db.close()


class TestGuestInfo:
    """Test guest mode FAQ endpoint."""

    # Author: Praveen Kumar Jayswal — guest info

    def test_working_hours_hi(self):
        r = client.post("/guest/info", json={
            "question": "काम के घंटे क्या हैं?",
            "language": "hi",
        })
        data = r.json()
        assert "सुबह 9:00 से शाम 5:00" in data["answer"]
        assert "सत्यापित नहीं" in data["answer"]
        assert data["source"] == "सामान्य जानकारी"
        assert data["requires_auth"] is False

    def test_working_hours_en(self):
        r = client.post("/guest/info", json={
            "question": "What are your working hours?",
            "language": "en",
        })
        data = r.json()
        assert "09:00" in data["answer"]
        assert "unverified" in data["answer"]

    def test_fee_inquiry_hi(self):
        r = client.post("/guest/info", json={
            "question": "शुल्क कितना है?",
            "language": "hi",
        })
        data = r.json()
        assert "प्रोसेसिंग शुल्क" in data["answer"]

    def test_auth_required_flagged(self):
        r = client.post("/guest/info", json={
            "question": "मेरा आवेदन स्थिति जांच करनी है",
            "language": "hi",
        })
        data = r.json()
        assert data["requires_auth"] is True

    def test_no_match_fallback(self):
        r = client.post("/guest/info", json={
            "question": "Aaj mausam kaisa hai?",
            "language": "hi",
        })
        data = r.json()
        assert data["source"] == "सिस्टम"

    def test_address_info_en(self):
        r = client.post("/guest/info", json={
            "question": "Where is the nearest office?",
            "language": "en",
        })
        data = r.json()
        assert "UMANG" in data["answer"]
        assert "citizen helpline" in data["answer"]
