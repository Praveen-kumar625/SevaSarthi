"""
Tests for authentication endpoints.

# Author: Praveen Kumar Jayswal — Aadhaar auth tests

Covers both verification methods, validation, audit logging,
progressive guidance, and PII safety.
"""

# Author: Praveen Kumar Jayswal — auth endpoint updates

import pytest
from fastapi.testclient import TestClient

from api.models import AuthAuditLog
from api.server import app
from tests.conftest import TestSession

# Author: Praveen Kumar Jayswal — Aadhaar fixtures

client = TestClient(app)

AADHAAR_ARUN = "123456789012"
AADHAAR_PRIYA = "987654321090"


class TestAadhaarAuth:
    """Test Aadhaar + DOB verification."""

    # Author: Praveen Kumar Jayswal — Aadhaar verification flow

    def test_valid_credentials(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": AADHAAR_ARUN,
            "date_of_birth": "15/03/1990",
            "session_id": "s1",
        })
        assert r.status_code == 200
        data = r.json()
        assert data["is_error"] is False
        assert data["citizen_profile"]["first_name"] == "Arun"
        assert data["citizen_profile"]["application_status"] == "in_review"

    def test_invalid_format_rejected_before_db(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": "12345678901",
            "date_of_birth": "01/01/1990",
            "session_id": "s2",
        })
        data = r.json()
        assert data["is_error"] is True
        assert "12 digits" in data["message"]

    def test_wrong_dob(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": AADHAAR_ARUN,
            "date_of_birth": "01/01/2000",
            "session_id": "s3",
        })
        data = r.json()
        assert data["is_error"] is True
        assert "जन्म तिथि" in data["message"] or "date" in data["message"].lower()

    def test_aadhaar_not_found(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": "111122223333",
            "date_of_birth": "01/01/1990",
            "session_id": "s4",
        })
        data = r.json()
        assert data["is_error"] is True
        assert "नहीं मिला" in data["message"] or "not found" in data["message"].lower()

    def test_too_short_aadhaar(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": "12345",
            "date_of_birth": "01/01/1990",
            "session_id": "s5",
        })
        data = r.json()
        assert data["is_error"] is True
        assert "12 digits" in data["message"]

    def test_aadhaar_with_spaces_accepted(self):
        spaced = AADHAAR_ARUN[:4] + " " + AADHAAR_ARUN[4:8] + " " + AADHAAR_ARUN[8:]
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": spaced,
            "date_of_birth": "15/03/1990",
            "session_id": "s6",
        })
        data = r.json()
        assert data["is_error"] is False
        assert data["citizen_profile"]["first_name"] == "Arun"


class TestAppRefAuth:
    """Test Application Reference + Last Name verification."""

    # Author: Praveen Kumar Jayswal — app-ref verification

    def test_valid_credentials(self):
        r = client.post("/auth/verify/app-ref", json={
            "app_ref": "2024-IN-0002",
            "last_name": "Patel",
            "session_id": "s10",
        })
        data = r.json()
        assert data["is_error"] is False
        assert data["citizen_profile"]["first_name"] == "Priya"

    def test_case_insensitive_lastname(self):
        r = client.post("/auth/verify/app-ref", json={
            "app_ref": "2024-IN-0002",
            "last_name": "patel",
            "session_id": "s11",
        })
        assert r.json()["is_error"] is False

    def test_wrong_lastname(self):
        r = client.post("/auth/verify/app-ref", json={
            "app_ref": "2024-IN-0002",
            "last_name": "Reddy",
            "session_id": "s12",
        })
        data = r.json()
        assert data["is_error"] is True
        assert "उपनाम" in data["message"] or "surname" in data["message"].lower() or "Soyad" in data["message"]

    def test_invalid_app_ref_format(self):
        r = client.post("/auth/verify/app-ref", json={
            "app_ref": "INVALID",
            "last_name": "Patel",
            "session_id": "s13",
        })
        data = r.json()
        assert data["is_error"] is True
        assert "YYYY-XX-NNNN" in data["message"]

    def test_app_ref_not_found(self):
        r = client.post("/auth/verify/app-ref", json={
            "app_ref": "2024-IN-9999",
            "last_name": "Nobody",
            "session_id": "s14",
        })
        data = r.json()
        assert data["is_error"] is True
        assert "नहीं मिला" in data["message"] or "not found" in data["message"].lower() or "bulunamadi" in data["message"]


class TestWebhookAuth:
    """Test webhook-compatible Aadhaar auth."""

    # Author: Praveen Kumar Jayswal — webhook aadhaar_last4

    def test_webhook_uses_aadhaar_last4(self):
        r = client.post("/auth/verify/webhook", json={
            "aadhaar_last4": "9012",
            "date_of_birth": "15/03/1990",
            "father_initial": "R",
        })
        # Generic error on mismatch; no raw Aadhaar leaked
        assert r.status_code in (200, 401)
        assert "987654321090" not in str(r.json())


class TestProgressiveGuidance:
    """Test that failure guidance changes per attempt number."""

    # Author: Praveen Kumar Jayswal — progressive guidance

    def test_attempt_1_guidance(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": "12345678901",
            "date_of_birth": "01/01/1990",
            "session_id": "g1",
            "attempt_number": 1,
        })
        assert "फिर" in r.json()["guidance"] or "retry" in r.json()["guidance"].lower() or "tekrar" in r.json()["guidance"].lower()

    def test_attempt_2_guidance_offers_alternative(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": "12345678901",
            "date_of_birth": "01/01/1990",
            "session_id": "g2",
            "attempt_number": 2,
        })
        guidance = r.json()["guidance"]
        assert "basvuru" in guidance.lower() or "अंतिम" in guidance or "son" in guidance.lower() or "application" in guidance.lower()

    def test_attempt_3_guidance_human_transfer(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": "12345678901",
            "date_of_birth": "01/01/1990",
            "session_id": "g3",
            "attempt_number": 3,
        })
        assert "operator" in r.json()["guidance"].lower() or "ऑपरेटर" in r.json()["guidance"]


class TestPIISafety:
    """Test that no raw PII leaks in responses."""

    # Author: Praveen Kumar Jayswal — PII safety

    def test_profile_has_no_full_lastname(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": AADHAAR_ARUN,
            "date_of_birth": "15/03/1990",
            "session_id": "pii1",
        })
        profile = r.json()["citizen_profile"]
        assert profile["last_name_initial"] == "S***"
        assert "Sharma" not in str(profile)

    def test_profile_has_no_aadhaar(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": AADHAAR_ARUN,
            "date_of_birth": "15/03/1990",
            "session_id": "pii2",
        })
        response_text = str(r.json())
        assert AADHAAR_ARUN not in response_text

    def test_profile_has_no_dob(self):
        r = client.post("/auth/verify/aadhaar", json={
            "aadhaar": AADHAAR_ARUN,
            "date_of_birth": "15/03/1990",
            "session_id": "pii3",
        })
        response_text = str(r.json())
        assert "15/03/1990" not in response_text


class TestAuditLog:
    """Test that auth attempts are logged for audit trail."""

    # Author: Praveen Kumar Jayswal — audit log

    def test_success_logged(self):
        client.post("/auth/verify/aadhaar", json={
            "aadhaar": AADHAAR_ARUN,
            "date_of_birth": "15/03/1990",
            "session_id": "audit1",
        })
        db = TestSession()
        log = db.query(AuthAuditLog).filter(AuthAuditLog.session_id == "audit1").first()
        assert log is not None
        assert log.result == "success"
        assert log.citizen_id_hash is not None
        assert log.failure_reason is None
        db.close()

    def test_failure_logged_with_reason(self):
        client.post("/auth/verify/aadhaar", json={
            "aadhaar": "12345678901",
            "date_of_birth": "01/01/1990",
            "session_id": "audit2",
        })
        db = TestSession()
        log = db.query(AuthAuditLog).filter(AuthAuditLog.session_id == "audit2").first()
        assert log is not None
        assert log.result == "failure"
        assert "format_invalid" in log.failure_reason
        db.close()

    def test_audit_has_no_raw_pii(self):
        client.post("/auth/verify/aadhaar", json={
            "aadhaar": AADHAAR_ARUN,
            "date_of_birth": "15/03/1990",
            "session_id": "audit3",
        })
        db = TestSession()
        log = db.query(AuthAuditLog).filter(AuthAuditLog.session_id == "audit3").first()
        assert log.citizen_id_hash != AADHAAR_ARUN
        assert len(log.citizen_id_hash) == 64
        db.close()
"""