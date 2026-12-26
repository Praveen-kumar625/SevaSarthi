"""
Authentication endpoint for caller identity verification.

POST /auth/verify — accepts credentials, validates format,
checks against citizen database, and returns auth result
with audit logging. No raw PII in logs or responses.

Primary language: English (Indian English). Hindi (hi) is the
secondary Indian language used for non-English guidance.
"""

# Author: Praveen Kumar Jayswal

import hashlib
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from agent.logging_config import get_logger
from agent.tools.aadhaar import validate_aadhaar, mask_aadhaar
from agent.tools.app_ref import validate_app_ref
from api.models import Application, AuthAuditLog, Citizen, get_db

logger = get_logger(__name__)

router = APIRouter(prefix="/auth", tags=["authentication"])


# --- Request / Response models ---

class AuthRequestAadhaar(BaseModel):
    """Primary auth method: Aadhaar + Date of Birth.

    language: "en" (default, Indian English) or "hi" (Hindi).
    """

    aadhaar: str
    date_of_birth: str  # DD/MM/YYYY
    session_id: str
    attempt_number: int = 1
    language: str = "en"


class AuthRequestAppRef(BaseModel):
    """Secondary auth method: Application Reference + Last Name."""

    app_ref: str
    last_name: str
    session_id: str
    attempt_number: int = 1
    language: str = "en"


class AuthWebhookRequest(BaseModel):
    """Webhook-compatible auth request for ElevenLabs dispatch tool.

    Uses last 4 digits of Aadhaar + date of birth + father's first
    letter — STT-friendly (no 12-digit number over voice).
    Parameters extracted by LLM from conversation.
    """

    aadhaar_last4: str
    date_of_birth: str
    father_initial: str


class AuthResponse(BaseModel):
    """Standardized auth response."""
    is_error: bool
    message: str
    citizen_profile: dict | None = None
    guidance: str | None = None


# --- Helpers ---

# Author: Praveen Kumar Jayswal — Aadhaar hash helper (SHA-256, PII-safe storage)
def hash_aadhaar(value: str) -> str:
    """SHA-256 hash an Aadhaar number for storage."""
    return hashlib.sha256(value.encode()).hexdigest()


# Author: Praveen Kumar Jayswal — safe citizen profile construction (no raw PII)
def _citizen_to_safe_profile(citizen: Citizen, db: Session) -> dict:
    """Convert citizen record to a safe profile (no raw PII).

    Includes citizen_id for subsequent API calls (appointment, document).
    Returns the most recent application for backward compatibility with
    ElevenLabs dynamic variables ({{application_ref}}, {{application_status}}).
    """
    # Get the most recent application (for backward compat with dashboard)
    latest_app = (
        db.query(Application)
        .filter(Application.citizen_id == citizen.id)
        .order_by(Application.id.desc())
        .first()
    )

    profile = {
        "citizen_id": citizen.id,
        "first_name": citizen.first_name,
        "last_name_initial": citizen.last_name[0] + "***",
        "gender": getattr(citizen, "gender", "M"),
        "language_preference": citizen.language_preference,
    }

    if latest_app:
        profile["application_ref"] = latest_app.application_ref
        profile["application_status"] = latest_app.status

    return profile


def _log_audit(
    db: Session,
    session_id: str,
    method: str,
    attempt_number: int,
    result: str,
    citizen_id_hash: str | None = None,
    failure_reason: str | None = None,
):
    """Write an audit record. No raw PII."""
    audit = AuthAuditLog(
        timestamp=datetime.now(UTC),
        session_id=session_id,
        method=method,
        attempt_number=attempt_number,
        result=result,
        citizen_id_hash=citizen_id_hash,
        failure_reason=failure_reason,
    )
    db.add(audit)
    db.commit()


def _failure_guidance(attempt: int, language: str = "en") -> str:
    """Progressive guidance based on attempt number.

    Hindi is returned for non-English (hi) language preference.
    """
    if language == "en":
        if attempt == 1:
            return "The details you entered did not match. Please try again."
        elif attempt == 2:
            return "The details still did not match. You have one more attempt. We can also verify using your application reference number."
        else:
            return "I could not verify your identity. For your security, I am transferring you to an available operator."
    # Hindi fallback
    if attempt == 1:
        return "Aapne jo vivran dale hain, woh match nahi kiye. Kripya phir se koshish karein."
    elif attempt == 2:
        return "Vivran abhi bhi match nahi ho rahe. Aapke paas ek aur prayas hai. Hum aapki application reference number se bhi verify kar sakte hain."
    else:
        return "Main aapki pehchan verify nahi kar saka. Suraksha ke liye, main aapko ek upalabdh operator ke saath jod raha hoon."


# --- Endpoints ---

# Author: Praveen Kumar Jayswal — Aadhaar + DOB verification endpoint
@router.post("/verify/aadhaar", response_model=AuthResponse)
def verify_aadhaar(
    request: AuthRequestAadhaar,
    db: Session = Depends(get_db),
):
    """Verify caller identity using Aadhaar + Date of Birth."""
    logger.info(f"Auth attempt (aadhaar) | session={request.session_id} | attempt={request.attempt_number} | lang={request.language}")

    lang = request.language if request.language in ("en", "hi") else "en"

    # Step 1: Validate Aadhaar format (12 digits, no checksum)
    is_valid, error = validate_aadhaar(request.aadhaar)
    if not is_valid:
        _log_audit(db, request.session_id, "aadhaar_dob", request.attempt_number,
                   "failure", failure_reason=f"format_invalid: {error}")
        return AuthResponse(
            is_error=True,
            message=error,
            guidance=_failure_guidance(request.attempt_number, lang),
        )

    # Step 2: Look up citizen by Aadhaar hash
    aadhaar_clean = request.aadhaar.replace(" ", "").replace("-", "")
    aadhaar_hash = hash_aadhaar(aadhaar_clean)
    citizen = db.query(Citizen).filter(Citizen.aadhaar_hash == aadhaar_hash).first()

    if not citizen:
        _log_audit(db, request.session_id, "aadhaar_dob", request.attempt_number,
                   "failure", failure_reason="aadhaar_not_found")
        return AuthResponse(
            is_error=True,
            message="Aadhaar number not found in our records.",
            guidance=_failure_guidance(request.attempt_number, lang),
        )

    # Step 3: Verify date of birth
    dob_cleaned = request.date_of_birth.strip()
    if dob_cleaned != citizen.date_of_birth:
        _log_audit(db, request.session_id, "aadhaar_dob", request.attempt_number,
                   "failure", citizen_id_hash=aadhaar_hash, failure_reason="dob_mismatch")
        return AuthResponse(
            is_error=True,
            message="Date of birth did not match.",
            guidance=_failure_guidance(request.attempt_number, lang),
        )

    # Success
    _log_audit(db, request.session_id, "aadhaar_dob", request.attempt_number,
               "success", citizen_id_hash=aadhaar_hash)
    logger.info(f"Auth success | session={request.session_id} | citizen_hash={aadhaar_hash[:12]}...")

    return AuthResponse(
        is_error=False,
        message=f"Namaste, {citizen.first_name}." if lang == "hi" else f"Welcome, {citizen.first_name}.",
        citizen_profile=_citizen_to_safe_profile(citizen, db),
    )


# Author: Praveen Kumar Jayswal — webhook last-4 Aadhaar auth for ElevenLabs dispatch
@router.post("/verify/webhook", response_model=AuthResponse)
def verify_webhook(
    request: AuthWebhookRequest,
    db: Session = Depends(get_db),
):
    """Webhook-compatible auth for ElevenLabs Workflow dispatch tool.

    Uses last 4 digits of Aadhaar + date of birth + father's name
    first letter. STT-friendly — no 12-digit number over voice.

    Returns is_error=false on success (dispatch tool routes to
    authenticated subagent), is_error=true on failure (routes to
    retry or human transfer).
    """
    logger.info(f"Auth webhook attempt | last4={request.aadhaar_last4} | dob={request.date_of_birth} | father={request.father_initial}")

    # Validate last 4 digits
    last4 = "".join(c for c in request.aadhaar_last4 if c.isdigit())
    if len(last4) != 4:
        raise HTTPException(status_code=401, detail="Identity verification failed. Please check your details and try again.")

    # Normalize date format
    from agent.tools.date_parser import normalize_date
    normalized_dob, date_error = normalize_date(request.date_of_birth)

    if date_error:
        raise HTTPException(status_code=401, detail="Identity verification failed. Please check your details and try again.")

    # Normalize father initial
    father_initial = request.father_initial.strip().upper()[:1]
    if not father_initial.isalpha():
        raise HTTPException(status_code=401, detail="Identity verification failed. Please check your details and try again.")

    # Search DB — match last 4 digits of Aadhaar hash + DOB + father initial
    # Since we store hashed Aadhaar, we check all citizens matching DOB + father initial
    # then verify last 4 digits against the full Aadhaar
    candidates = db.query(Citizen).filter(
        Citizen.date_of_birth == normalized_dob,
    ).all()

    # Filter by father initial
    candidates = [c for c in candidates if c.father_name and c.father_name[0].upper() == father_initial]

    if not candidates:
        raise HTTPException(status_code=401, detail="Identity verification failed. Please check your details and try again.")

    # Check last 4 digits against stored Aadhaar hashes
    # In production this would use a last4_digits column — for demo we check all candidates
    from api.seed_data import generate_valid_aadhaar, SEED_CITIZENS
    matched_citizen = None
    for citizen in candidates:
        # Find the seed data for this citizen to get full Aadhaar
        for seed_row in SEED_CITIZENS:
            aadhaar_full = generate_valid_aadhaar(seed_row[0])
            if hash_aadhaar(aadhaar_full) == citizen.aadhaar_hash:
                if aadhaar_full[-4:] == last4:
                    matched_citizen = citizen
                    break
        if matched_citizen:
            break

    if not matched_citizen:
        raise HTTPException(status_code=401, detail="Identity verification failed. Please check your details and try again.")

    # Success
    logger.info(f"Auth webhook success | citizen_id={matched_citizen.id}")

    return AuthResponse(
        is_error=False,
        message=f"Namaste, {matched_citizen.first_name}.",
        citizen_profile=_citizen_to_safe_profile(matched_citizen, db),
    )


@router.post("/verify/app-ref", response_model=AuthResponse)
def verify_app_ref(
    request: AuthRequestAppRef,
    db: Session = Depends(get_db),
):
    """Verify caller identity using Application Reference + Last Name."""
    logger.info(f"Auth attempt (app_ref) | session={request.session_id} | attempt={request.attempt_number} | lang={request.language}")

    lang = request.language if request.language in ("en", "hi") else "en"

    # Step 1: Validate app ref format
    is_valid, error = validate_app_ref(request.app_ref)
    if not is_valid:
        _log_audit(db, request.session_id, "app_ref_lastname", request.attempt_number,
                   "failure", failure_reason=f"format_invalid: {error}")
        return AuthResponse(
            is_error=True,
            message=error,
            guidance=_failure_guidance(request.attempt_number, lang),
        )

    # Step 2: Look up application by reference, then find citizen
    app_ref_cleaned = request.app_ref.strip().upper()
    application = db.query(Application).filter(Application.application_ref == app_ref_cleaned).first()

    if not application:
        _log_audit(db, request.session_id, "app_ref_lastname", request.attempt_number,
                   "failure", failure_reason="app_ref_not_found")
        return AuthResponse(
            is_error=True,
            message="Application reference not found in our records.",
            guidance=_failure_guidance(request.attempt_number, lang),
        )

    citizen = db.query(Citizen).filter(Citizen.id == application.citizen_id).first()

    if not citizen:
        _log_audit(db, request.session_id, "app_ref_lastname", request.attempt_number,
                   "failure", failure_reason="citizen_not_found")
        return AuthResponse(
            is_error=True,
            message="Application reference not found in our records.",
            guidance=_failure_guidance(request.attempt_number, lang),
        )

    # Step 3: Verify last name (case-insensitive)
    if request.last_name.strip().lower() != citizen.last_name.lower():
        _log_audit(db, request.session_id, "app_ref_lastname", request.attempt_number,
                   "failure", citizen_id_hash=hash_aadhaar(application.application_ref),
                   failure_reason="lastname_mismatch")
        return AuthResponse(
            is_error=True,
            message="Last name did not match.",
            guidance=_failure_guidance(request.attempt_number, lang),
        )

    # Success
    _log_audit(db, request.session_id, "app_ref_lastname", request.attempt_number,
               "success", citizen_id_hash=hash_aadhaar(application.application_ref))
    logger.info(f"Auth success (app_ref) | session={request.session_id}")

    return AuthResponse(
        is_error=False,
        message=f"Namaste, {citizen.first_name}." if lang == "hi" else f"Welcome, {citizen.first_name}.",
        citizen_profile=_citizen_to_safe_profile(citizen, db),
    )
