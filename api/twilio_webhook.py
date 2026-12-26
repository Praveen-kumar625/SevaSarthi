"""
Twilio personalization webhook for ElevenLabs.

Called automatically when an inbound Twilio call arrives. ElevenLabs
sends caller_id, agent_id, called_number, call_sid. We look up the
caller in our DB and return dynamic_variables + conversation overrides.

Hybrid silent auth:
  - Known number → partial auth (only Aadhaar last 4 needed)
  - Unknown number → full KBA (3 fields)

Primary language: English (Indian English). Hindi (hi) is the
secondary Indian language.
"""

# Author: Praveen Kumar Jayswal

import base64
import hashlib
import hmac
import os

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from agent.logging_config import get_logger
from api.models import Citizen, get_db

logger = get_logger(__name__)

router = APIRouter(tags=["twilio"])


def _twilio_signature_valid(url: str, params: dict, signature: str, auth_token: str) -> bool:
    """Twilio request signature: base64(HMAC-SHA1(token, url + sorted k+v)).

    Twilio's documented scheme for its webhooks; implemented with the
    standard library so no new dependency is needed.
    """
    payload = url + "".join(f"{key}{params[key]}" for key in sorted(params))
    digest = hmac.new(auth_token.encode(), payload.encode(), hashlib.sha1).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(signature, expected)


def _require_twilio_signature(http_request: Request, params: dict, signature: str) -> None:
    """Validate X-Twilio-Signature when one is sent; fail closed on demand.

    ElevenLabs' personalisation webhook is JSON and may not carry a
    Twilio signature, so by default a missing signature is allowed
    (with a warning) but a present-but-invalid one is rejected. Set
    TWILIO_REQUIRE_SIGNATURE=true once the caller is confirmed to
    sign requests: then a missing token or signature is a 403.
    TWILIO_WEBHOOK_URL overrides the signed URL when behind a proxy
    (Twilio signs the public URL it was configured with).
    """
    auth_token = os.getenv("TWILIO_AUTH_TOKEN", "")
    required = os.getenv("TWILIO_REQUIRE_SIGNATURE", "").lower() == "true"
    if required and (not auth_token or not signature):
        raise HTTPException(status_code=403, detail="Forbidden")
    if signature:
        if not auth_token:
            raise HTTPException(status_code=403, detail="Forbidden")
        url = os.getenv("TWILIO_WEBHOOK_URL", "") or str(http_request.url)
        if not _twilio_signature_valid(url, params, signature, auth_token):
            raise HTTPException(status_code=403, detail="Forbidden")
    elif auth_token:
        logger.warning("Twilio inbound without signature; set TWILIO_REQUIRE_SIGNATURE=true to fail closed")


def _mask_phone(phone: str) -> str:
    """Log-safe phone form: only the last two digits survive."""
    digits = "".join(c for c in phone if c.isdigit())
    return f"***{digits[-2:]}" if len(digits) >= 2 else "***"


# Author: Praveen Kumar Jayswal — Twilio inbound request model
class TwilioInboundRequest(BaseModel):
    """Request from ElevenLabs when a Twilio inbound call arrives."""
    caller_id: str
    agent_id: str
    called_number: str
    call_sid: str


# Author: Praveen Kumar Jayswal — personalization endpoint returning dynamic variables
@router.post("/twilio/inbound")
def twilio_personalization(
    request: TwilioInboundRequest,
    http_request: Request,
    db: Session = Depends(get_db),
    x_twilio_signature: str = Header(default=""),
):
    """Personalize conversation based on caller phone number.

    Returns ElevenLabs conversation_initiation_client_data format.
    If caller is recognized, returns their name and partial auth flag.
    If not recognized, returns default greeting.
    """
    _require_twilio_signature(http_request, request.model_dump(), x_twilio_signature)
    caller = request.caller_id
    logger.info(f"Twilio inbound | caller={_mask_phone(caller)} | call_sid={request.call_sid}")

    # Look up citizen by phone number
    citizen = db.query(Citizen).filter(Citizen.phone_number == caller).first()

    if citizen:
        logger.info("Twilio inbound | recognized caller")

        # Author: Praveen Kumar Jayswal — known-caller response with Aadhaar last-4 partial auth
        lang = citizen.language_preference if citizen.language_preference in ("en", "hi") else "en"
        if lang == "hi":
            first_msg = (
                f"नमस्ते {citizen.first_name}, नागरिक सेवाओं में आपका स्वागत है। "
                f"कृपया अपने आधार नंबर के अंतिम 4 अंक बताएं।"
            )
        else:
            first_msg = (
                f"Hello {citizen.first_name}, welcome to Citizen Services. "
                f"Please tell me the last 4 digits of your Aadhaar number."
            )

        return {
            "type": "conversation_initiation_client_data",
            "dynamic_variables": {
                "caller_name": citizen.first_name,
                "caller_known": "true",
                "citizen_id": str(citizen.id),
                "language_preference": lang,
            },
            "conversation_config_override": {
                "agent": {
                    "first_message": first_msg,
                    "language": lang,
                },
            },
        }

    else:
        # Unknown caller — standard greeting, full KBA required
        logger.info(f"Twilio inbound | unknown caller | caller={_mask_phone(caller)}")

        return {
            "type": "conversation_initiation_client_data",
            "dynamic_variables": {
                "caller_known": "false",
            },
        }
