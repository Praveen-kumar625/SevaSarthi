"""
Tests for edge case handling — Aadhaar format variations, date parsing,
partial Aadhaar extraction.

# Author: Praveen Kumar Jayswal — Aadhaar edge cases
"""

# Author: Praveen Kumar Jayswal — edge case rewrite

import pytest
from agent.tools.aadhaar import (
    validate_aadhaar,
    normalize_aadhaar_input,
    extract_partial_aadhaar,
    mask_aadhaar,
)
from agent.tools.date_parser import normalize_date


class TestNormalizeAadhaarInput:
    """Test Aadhaar input normalization from voice."""

    # Author: Praveen Kumar Jayswal — Aadhaar normalization

    def test_clean_digits(self):
        assert normalize_aadhaar_input("123456789012") == "123456789012"

    def test_spaces(self):
        assert normalize_aadhaar_input("1234 5678 9012") == "123456789012"

    def test_dashes(self):
        assert normalize_aadhaar_input("1234-5678-9012") == "123456789012"

    def test_mixed_separators(self):
        assert normalize_aadhaar_input("1234 5678-9012") == "123456789012"

    def test_with_text(self):
        assert normalize_aadhaar_input("mera aadhaar number 123456789012") == "123456789012"

    def test_with_hindi_text(self):
        assert normalize_aadhaar_input("mera aadhaar number 123 45 678 90 12 hai") == "123456789012"


class TestExtractPartialAadhaar:
    """Test partial Aadhaar extraction from voice."""

    # Author: Praveen Kumar Jayswal — partial extraction

    def test_full_number(self):
        digits, hint = extract_partial_aadhaar("123456789012")
        assert hint == "full"
        assert digits == "123456789012"

    def test_last_digits(self):
        digits, hint = extract_partial_aadhaar("aakhri 9012 se khatam")
        assert hint == "last_digits"
        assert digits == "9012"

    def test_antim_digits(self):
        digits, hint = extract_partial_aadhaar("antim 4567")
        assert hint == "last_digits"
        assert digits == "4567"

    def test_first_digits(self):
        digits, hint = extract_partial_aadhaar("pehle 1234")
        assert hint == "first_digits"
        assert digits == "1234"

    def test_partial_digits(self):
        digits, hint = extract_partial_aadhaar("12345")
        assert hint == "partial"
        assert digits == "12345"

    def test_no_digits(self):
        digits, hint = extract_partial_aadhaar("nahi pata")
        assert hint == "none"
        assert digits is None


class TestDateNormalization:
    """Test date parsing from various voice input formats."""

    # Author: Praveen Kumar Jayswal — Hindi/English date parsing

    def test_slash_format(self):
        date, err = normalize_date("15/03/1990")
        assert date == "15/03/1990"
        assert err == ""

    def test_dot_format(self):
        date, err = normalize_date("15.03.1990")
        assert date == "15/03/1990"

    def test_dash_format(self):
        date, err = normalize_date("15-03-1990")
        assert date == "15/03/1990"

    def test_hindi_month_name(self):
        date, err = normalize_date("15 मार्च 1990")
        assert date == "15/03/1990"

    def test_hindi_month_lowercase(self):
        date, err = normalize_date("15 मार्च 1990")
        assert date == "15/03/1990"

    def test_english_month(self):
        date, err = normalize_date("March 15, 1990")
        assert date == "15/03/1990"

    def test_english_month_no_comma(self):
        date, err = normalize_date("March 15 1990")
        assert date == "15/03/1990"

    def test_reversed_order(self):
        date, err = normalize_date("1990 मार्च 15")
        assert date == "15/03/1990"

    def test_iso_format(self):
        date, err = normalize_date("1990-03-15")
        assert date == "15/03/1990"

    def test_single_digit_day(self):
        date, err = normalize_date("5/3/1990")
        assert date == "05/03/1990"

    def test_invalid_format(self):
        date, err = normalize_date("pandrah maarch unnis sau nabbe")
        assert date is None
        assert "समझ" in err or "anlayamadim" in err.lower()

    def test_all_hindi_months(self):
        months = {
            "जनवरी": "01", "फरवरी": "02", "मार्च": "03", "अप्रैल": "04",
            "मई": "05", "जून": "06", "जुलाई": "07", "अगस्त": "08",
            "सितंबर": "09", "अक्टूबर": "10", "नवंबर": "11", "दिसंबर": "12",
        }
        for name, num in months.items():
            date, err = normalize_date(f"1 {name} 2000")
            assert date == f"01/{num}/2000", f"Failed for {name}"
"""