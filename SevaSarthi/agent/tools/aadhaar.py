"""
Aadhaar (Indian National ID) validation.

Validates the 12-digit Aadhaar number format. This is a deterministic
utility — not an LLM tool. Called before DB lookup to reject obviously
invalid numbers.

Aadhaar rules:
- Exactly 12 digits
- No public checksum (unlike TC Kimlik / e-Devlet style validation)
- First digit cannot be 0
- Reject all-same digits and placeholder values (e.g. 000000000000, 123456789012)
- Mask as ****1234 (last 4 digits only)

Handles voice input edge cases:
- Spaces/dashes between digits ("123 456 789 012")
- Partial input ("sonu 9012 ile biten" / "antim 4 ank") → extract_partial_aadhaar()
- Repeated digits from correction cleaned by strip
"""

# Author: Praveen Kumar Jayswal

import re

# Author: Praveen Kumar Jayswal — Aadhaar input normalization (voice STT-friendly)
def normalize_aadhaar_input(raw_input: str) -> str:
    """Normalize voice input into a clean digit string.

    Handles various ways callers speak their Aadhaar:
    - "123 456 789 012" → "123456789012"
    - "123-456-789-012" → "123456789012"
    - "Aadhaar 123456789012" → "123456789012"
    - "merra number 123 45 678 90 12" → "123456789012"
    """
    return "".join(c for c in raw_input if c.isdigit())


def extract_partial_aadhaar(raw_input: str) -> tuple[str | None, str]:
    """Extract partial Aadhaar info from voice input.

    Handles cases like:
    - "antim 4 ank 9012" → (last_digits="9012", hint="last_4")
    - "pehle 4 ank 1234" → (first_digits="1234", hint="first_4")
    - Full number → (full_number, hint="full")

    Returns:
        Tuple of (extracted_digits or None, hint_type).
    """
    text = raw_input.lower()
    digits = normalize_aadhaar_input(raw_input)

    # Full number provided
    if len(digits) == 12:
        return digits, "full"

    # "antim X ank" / "antim X hanse" / "last X digits"
    last_match = re.search(r'(?:antim|last)\s*(\d{2,4})', text)
    if last_match:
        return last_match.group(1), "last_digits"

    # "pehle X ank" / "shuruat X" / "first X digits"
    first_match = re.search(r'(?:pehle|shuruat|first)\s*(\d{2,4})', text)
    if first_match:
        return first_match.group(1), "first_digits"

    # Just digits but not 12
    if digits and len(digits) != 12:
        return digits, "partial"

    return None, "none"


def validate_aadhaar(aadhaar: str) -> tuple[bool, str]:
    """Validate an Aadhaar number format.

    Aadhaar has no public checksum — only format checks:
    - Exactly 12 digits
    - First digit not 0
    - Not all same digits
    - Not a known placeholder

    Args:
        aadhaar: The Aadhaar string (may contain spaces, dashes, etc).

    Returns:
        Tuple of (is_valid, error_message).
        If valid, error_message is empty.
    """
    cleaned = normalize_aadhaar_input(aadhaar)

    if len(cleaned) != 12:
        return False, f"Aadhaar must be 12 digits, got {len(cleaned)}"

    if cleaned[0] == "0":
        return False, "Aadhaar cannot start with 0"

    if len(set(cleaned)) == 1:
        return False, "Invalid Aadhaar (all digits same)"

    # Known placeholder / example values
    if cleaned in ("000000000000", "111111111111", "123456789012", "999999999999"):
        return False, "Invalid Aadhaar (placeholder value not allowed)"

    return True, ""


# Author: Praveen Kumar Jayswal — Aadhaar masking (last 4 digits only, PII-safe)
def mask_aadhaar(aadhaar: str) -> str:
    """Mask an Aadhaar for safe logging/display.

    Example: "123456789012" → "****9012"
    Only the last 4 digits are shown.
    """
    cleaned = normalize_aadhaar_input(aadhaar)
    if len(cleaned) != 12:
        return "***INVALID***"
    return f"****{cleaned[-4:]}"
