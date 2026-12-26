"""
PII recognisers and redaction for Indian identifiers (pure Python).

Pattern adapted from research on PII-recogniser design (regex recogniser
+ checksum validation + masked output); all code here is original.

Recognisers:
- Aadhaar: 12 digits, plain or grouped 4-4-4 with space/dash. The
  Verhoeff checksum (the algorithm UIDAI uses) is reported as a
  confidence signal only: redaction happens whether or not the
  checksum passes, because a mistyped Aadhaar is still personal data.
  A passing checksum never proves a number was issued.
- PAN: 5 letters, 4 digits, 1 letter; 4th letter is the holder type.
- Indian mobile: 10 digits starting 6-9, optional +91 / 91 / 0 prefix.
- Date of birth: D/M/YYYY (also dot/dash separators) and
  "1 January 1990" word form, year kept.
- API keys (BYOK): sk- / AIza style provider keys and header/assignment
  forms (X-User-Api-Key:, api_key=, quoted/JSON assignments,
  Authorization: Bearer ..., a bare Bearer token), masked in
  full — not even the last 4 are kept in logs.

Nothing here stores or returns a raw identifier: findings carry only
the kind, the span, and the masked form. This module does not replace
agent.tools.aadhaar.validate_aadhaar (the auth-path format check);
it is for recognising and masking PII in free text such as logs.
"""

# Author: Praveen Kumar Jayswal

import re
from dataclasses import dataclass

# Verhoeff checksum tables (dihedral group D5; standard constants of
# the published algorithm, not copied code).
_D = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 2, 3, 4, 0, 6, 7, 8, 9, 5),
    (2, 3, 4, 0, 1, 7, 8, 9, 5, 6),
    (3, 4, 0, 1, 2, 8, 9, 5, 6, 7),
    (4, 0, 1, 2, 3, 9, 5, 6, 7, 8),
    (5, 9, 8, 7, 6, 0, 4, 3, 2, 1),
    (6, 5, 9, 8, 7, 1, 0, 4, 3, 2),
    (7, 6, 5, 9, 8, 2, 1, 0, 4, 3),
    (8, 7, 6, 5, 9, 3, 2, 1, 0, 4),
    (9, 8, 7, 6, 5, 4, 3, 2, 1, 0),
)
_P = (
    (0, 1, 2, 3, 4, 5, 6, 7, 8, 9),
    (1, 5, 7, 6, 2, 8, 3, 0, 9, 4),
    (5, 8, 0, 3, 7, 9, 6, 1, 4, 2),
    (8, 9, 1, 6, 0, 4, 3, 5, 2, 7),
    (9, 4, 5, 3, 1, 2, 6, 8, 7, 0),
    (4, 2, 8, 6, 5, 7, 3, 9, 0, 1),
    (2, 7, 9, 3, 8, 0, 6, 4, 1, 5),
    (7, 0, 4, 6, 9, 1, 3, 2, 5, 8),
)


def verhoeff_valid(digits: str) -> bool:
    """True if a digit string passes the Verhoeff checksum."""
    if not digits.isdigit():
        return False
    check = 0
    for i, ch in enumerate(reversed(digits)):
        check = _D[check][_P[i % 8][int(ch)]]
    return check == 0


def aadhaar_checksum_ok(value: str) -> bool:
    """Format + Verhoeff check for one Aadhaar candidate.

    Separators (space/dash) are ignored. This is a recogniser aid,
    not proof of issuance, and the value is never stored.
    """
    digits = re.sub(r"[\s-]", "", value)
    return (
        len(digits) == 12
        and digits.isdigit()
        and digits[0] in "23456789"
        and verhoeff_valid(digits)
    )


@dataclass(frozen=True)
class PiiFinding:
    """One recognised identifier. Deliberately has no raw-value field."""

    kind: str  # "api_key" | "aadhaar" | "pan" | "mobile" | "dob"
    start: int
    end: int
    masked: str
    checksum_ok: bool | None = None  # Aadhaar only; None otherwise


def _mask_last4(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    return f"****{digits[-4:]}"


def _mask_pan(raw: str) -> str:
    return f"******{raw[-4:].upper()}"


def _mask_dob(raw: str) -> str:
    return f"**/**/{raw[-4:]}"


def _mask_api_key(raw: str) -> str:
    return "sk-****"


def _mask_key_assignment(raw: str) -> str:
    match = re.match(
        r"(?i)[\"']?(x-user-api-key|api[_-]?key|authorization)"
        r"[\"']?(\s*[:=]\s*)",
        raw,
    )
    if match:
        return f"{match.group(1)}{match.group(2)}****"
    return "****"


def _mask_bearer(raw: str) -> str:
    return "Bearer ****"


# Order is priority when spans overlap: API keys first (a key must
# never be partly eaten by a digit pattern), then Aadhaar before
# mobile, so a 12-digit number is never partly eaten as a mobile.
_PATTERNS = (
    (
        "api_key",
        re.compile(
            r"(?i)[\"']?\b(?:x-user-api-key|api[_-]?key|authorization)"
            r"[\"']?\s*[:=]\s*[\"']?(?:bearer\s+)?[^\s,;\"']+"
        ),
        _mask_key_assignment,
    ),
    (
        "api_key",
        re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{8,}"),
        _mask_bearer,
    ),
    (
        "api_key",
        # sk-... covers OpenAI, Anthropic (sk-ant-), OpenRouter
        # (sk-or-) and DeepSeek; AIza... is the Google Gemini key
        # shape; gsk_... is Groq's.
        re.compile(r"\b(?:sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{8,}|AIza[0-9A-Za-z_\-]{20,}|gsk_[A-Za-z0-9_\-]{20,})"),
        _mask_api_key,
    ),
    (
        "aadhaar",
        re.compile(r"(?<!\d)(?:\d{12}|\d{4}[ .-]\d{4}[ .-]\d{4})(?!\d)"),
        _mask_last4,
    ),
    (
        "pan",
        re.compile(r"\b[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z]\b", re.IGNORECASE),
        _mask_pan,
    ),
    (
        "mobile",
        re.compile(
            r"(?<!\d)(?:\+91[ -]?|91[ -]|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)"
        ),
        _mask_last4,
    ),
    (
        "dob",
        re.compile(r"\b\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4}\b"),
        _mask_dob,
    ),
    (
        "dob",
        re.compile(
            r"(?i)\b\d{1,2}\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|"
            r"apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
            r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
            r"\s+\d{4}\b"
        ),
        _mask_dob,
    ),
)


def find_pii(text: str) -> list[PiiFinding]:
    """Recognise PII in free text; findings never contain raw values."""
    candidates: list[tuple[int, int, int, PiiFinding]] = []
    for priority, (kind, pattern, mask) in enumerate(_PATTERNS):
        for match in pattern.finditer(text):
            raw = match.group()
            checksum = aadhaar_checksum_ok(raw) if kind == "aadhaar" else None
            finding = PiiFinding(
                kind=kind,
                start=match.start(),
                end=match.end(),
                masked=mask(raw),
                checksum_ok=checksum,
            )
            candidates.append((match.start(), priority, match.end(), finding))

    findings: list[PiiFinding] = []
    occupied_until = -1
    for _start, _priority, _end, finding in sorted(candidates):
        if finding.start < occupied_until:
            continue  # overlaps an already-accepted, higher-priority span
        findings.append(finding)
        occupied_until = finding.end
    return findings


def redact_pii(text: str) -> str:
    """Return text with every recognised identifier masked (last 4 kept)."""
    findings = find_pii(text)
    if not findings:
        return text
    parts: list[str] = []
    cursor = 0
    for finding in findings:
        parts.append(text[cursor : finding.start])
        parts.append(finding.masked)
        cursor = finding.end
    parts.append(text[cursor:])
    return "".join(parts)


def redact_api_keys(text: str) -> str:
    """Mask only API-key shapes, leaving other identifiers intact.

    Used on chat message bodies before they reach the graph/LLM: a
    citizen who pastes their BYOK key into the chat (instead of the
    settings header) must not have it sent to the model, echoed, or
    stored — while Aadhaar last-4/DOB the auth flow legitimately
    reads from the conversation keep working.
    """
    findings = [f for f in find_pii(text) if f.kind == "api_key"]
    if not findings:
        return text
    parts: list[str] = []
    cursor = 0
    for finding in findings:
        parts.append(text[cursor : finding.start])
        parts.append(finding.masked)
        cursor = finding.end
    parts.append(text[cursor:])
    return "".join(parts)
