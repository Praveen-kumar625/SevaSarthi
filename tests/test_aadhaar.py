"""
Tests for Aadhaar (Indian UIDAI) validation and masking.

Validates 12-digit Aadhaar numbers (no checksum algorithm). Covers
format validation, masking for logs, and partial extraction.
"""

# Author: Praveen Kumar Jayswal — Aadhaar test suite

from agent.tools.aadhaar import (
    validate_aadhaar,
    mask_aadhaar,
    normalize_aadhaar_input,
    extract_partial_aadhaar,
)

VALID_AADHAAR = "234567890123"


class TestValidateAadhaar:
    """Test Aadhaar 12-digit format validation."""

    # Author: Praveen Kumar Jayswal — valid-format Aadhaar
    def test_valid_aadhaar(self):
        is_valid, error = validate_aadhaar(VALID_AADHAAR)
        assert is_valid, f"Expected valid but got: {error}"

    def test_rejects_wrong_length_short(self):
        is_valid, error = validate_aadhaar("23456789012")
        assert not is_valid
        assert "12 digits" in error

    def test_rejects_wrong_length_long(self):
        is_valid, error = validate_aadhaar("2345678901234")
        assert not is_valid
        assert "12 digits" in error

    def test_rejects_non_digits(self):
        is_valid, error = validate_aadhaar("abcdefghijkl")
        assert not is_valid
        assert "12 digits" in error

    def test_rejects_all_same_digits(self):
        is_valid, error = validate_aadhaar("000000000000")
        assert not is_valid
        assert error == "Invalid Aadhaar (all digits same)"

    def test_rejects_placeholder_pattern(self):
        is_valid, error = validate_aadhaar("111111111111")
        assert not is_valid
        assert error == "Invalid Aadhaar (all digits same)"

    def test_rejects_known_example_placeholder(self):
        is_valid, error = validate_aadhaar("123456789012")
        assert not is_valid
        assert error == "Invalid Aadhaar (placeholder value not allowed)"

    def test_strips_whitespace(self):
        is_valid, _ = validate_aadhaar("2345 6789 0123")
        assert is_valid

    def test_strips_dashes(self):
        is_valid, _ = validate_aadhaar("2345-6789-0123")
        assert is_valid

    def test_empty_string(self):
        is_valid, error = validate_aadhaar("")
        assert not is_valid
        assert "12 digits" in error


class TestNormalizeAadhaarInput:
    """Test Aadhaar input normalization from voice."""

    # Author: Praveen Kumar Jayswal — Aadhaar normalization

    def test_clean_digits(self):
        assert normalize_aadhaar_input(VALID_AADHAAR) == VALID_AADHAAR

    def test_spaces(self):
        assert normalize_aadhaar_input("2345 6789 0123") == VALID_AADHAAR

    def test_dashes(self):
        assert normalize_aadhaar_input("2345-6789-0123") == VALID_AADHAAR

    def test_mixed_separators(self):
        assert normalize_aadhaar_input("2345 6789-0123") == VALID_AADHAAR

    def test_with_text(self):
        assert normalize_aadhaar_input(f"Aadhaar number {VALID_AADHAAR}") == VALID_AADHAAR


class TestExtractPartialAadhaar:
    """Test partial Aadhaar extraction from voice."""

    # Author: Praveen Kumar Jayswal — partial Aadhaar extraction

    def test_full_number(self):
        digits, hint = extract_partial_aadhaar(VALID_AADHAAR)
        assert hint == "full"
        assert digits == VALID_AADHAAR

    def test_last_digits(self):
        digits, hint = extract_partial_aadhaar("last 0123")
        assert hint == "last_digits"
        assert digits == "0123"

    def test_first_digits(self):
        digits, hint = extract_partial_aadhaar("pehle 2345")
        assert hint == "first_digits"
        assert digits == "2345"

    def test_partial_digits(self):
        digits, hint = extract_partial_aadhaar("234567")
        assert hint == "partial"
        assert digits == "234567"

    def test_no_digits(self):
        digits, hint = extract_partial_aadhaar("nahi pata")
        assert hint == "none"
        assert digits is None


class TestMaskAadhaar:
    """Test Aadhaar masking for logs."""

    # Author: Praveen Kumar Jayswal — Aadhaar masking (last 4 visible)

    def test_mask_valid(self):
        assert mask_aadhaar(VALID_AADHAAR) == "****0123"

    def test_mask_invalid_length(self):
        assert mask_aadhaar("234567") == "***INVALID***"

    def test_mask_with_spaces(self):
        assert mask_aadhaar("2345 6789 0123") == "****0123"