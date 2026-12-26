"""
Tests for PII recognisers (agent.tools.pii) and the citation gate
(agent.tools.citation_gate), including golden grounded-answer cases.

All identifiers below are fictional. Pure-Python utilities: no DB,
no network, no LLM.
"""

# Author: Praveen Kumar Jayswal — PII + citation gate test suite

import pytest

from agent.tools.citation_gate import check_citations, extract_claims
from agent.tools.pii import (
    aadhaar_checksum_ok,
    find_pii,
    redact_pii,
    verhoeff_valid,
)

# Fictional 12-digit number whose Verhoeff checksum passes, and the
# same number with the last digit changed so the checksum fails.
CHECKSUM_OK = "234567890124"
CHECKSUM_BAD = "234567890123"


class TestVerhoeff:
    def test_published_example(self):
        assert verhoeff_valid("2363")

    def test_checksum_ok_aadhaar(self):
        assert aadhaar_checksum_ok(CHECKSUM_OK)
        assert aadhaar_checksum_ok("2345 6789 0124")

    def test_checksum_bad_aadhaar(self):
        assert not aadhaar_checksum_ok(CHECKSUM_BAD)

    def test_rejects_wrong_shape(self):
        assert not aadhaar_checksum_ok("23456789012")  # 11 digits
        assert not aadhaar_checksum_ok("034567890124")  # starts with 0
        assert not aadhaar_checksum_ok("not-a-number")


class TestRedactPii:
    def test_aadhaar_plain_and_grouped(self):
        assert redact_pii(f"id {CHECKSUM_BAD} ok") == "id ****0123 ok"
        assert redact_pii("id 2345 6789 0123 ok") == "id ****0123 ok"
        assert redact_pii("id 2345-6789-0123 ok") == "id ****0123 ok"

    def test_aadhaar_redacted_even_if_checksum_fails(self):
        # A mistyped Aadhaar is still personal data.
        findings = find_pii(CHECKSUM_BAD)
        assert findings[0].kind == "aadhaar"
        assert findings[0].checksum_ok is False
        assert redact_pii(CHECKSUM_BAD) == "****0123"

    def test_pan(self):
        assert redact_pii("PAN ABCPE1234F filed") == "PAN ******234F filed"
        assert redact_pii("pan abcpe1234f filed") == "pan ******234F filed"

    def test_mobile_forms(self):
        for raw in ("9876543210", "+919876543210", "+91 98765 43210",
                    "91-9876543210", "09876543210"):
            assert redact_pii(f"call {raw} now") == "call ****3210 now", raw

    def test_dob_keeps_year_only(self):
        assert redact_pii("DOB 15/03/1990") == "DOB **/**/1990"

    def test_multiple_in_one_line(self):
        text = f"Aadhaar {CHECKSUM_BAD}, PAN ABCPE1234F, call 9876543210"
        assert redact_pii(text) == "Aadhaar ****0123, PAN ******234F, call ****3210"

    def test_non_pii_unchanged(self):
        assert redact_pii("Attempt 3 of 3, ref 2024-IN-0001") == \
            "Attempt 3 of 3, ref 2024-IN-0001"
        assert redact_pii("Agent started session") == "Agent started session"

    def test_findings_never_carry_raw_value(self):
        for finding in find_pii(f"{CHECKSUM_OK} ABCPE1234F 9876543210"):
            assert CHECKSUM_OK not in repr(finding)
            assert "ABCPE1234F" not in repr(finding)
            assert "9876543210" not in repr(finding)


class TestCitationGate:
    def test_supported_fee_and_date(self):
        report = check_citations(
            "The fee is ₹1,500 and the last date is 15/03/2026.",
            "Passport fee 1500 rupees. Apply before 2026-03-15.",
        )
        assert report.ok and report.checked == 2 and not report.unsupported

    def test_invented_fee_flagged(self):
        report = check_citations("The fee is ₹500.", "Passport fee 1500 rupees.")
        assert not report.ok
        assert [c.normalized for c in report.unsupported] == ["500"]

    def test_no_substring_support(self):
        # 500 must not pass just because 1500 contains it.
        assert not check_citations("Pay 500", "Pay 1500").ok

    def test_no_claims_passes(self):
        report = check_citations("Please visit the office.", "")
        assert report.ok and report.checked == 0

    def test_claim_with_empty_source_flagged(self):
        assert not check_citations("Fee ₹200", []).ok

    def test_multiple_source_chunks(self):
        report = check_citations(
            "Fee ₹200, valid 30 days.",
            ["Civil registry fee 200.", "Appeal within 30 days."],
        )
        assert report.ok

    def test_percent_forms_match(self):
        assert check_citations("50% done", "50 percent complete").ok

    def test_date_forms_match(self):
        assert check_citations("on March 15, 2026", "date 15/03/2026").ok
        assert not check_citations("on 16/03/2026", "date 15/03/2026").ok

    def test_claim_kinds(self):
        claims = extract_claims("Pay Rs. 200 by 15 March 2026, 3 copies.")
        assert [(c.kind, c.normalized) for c in claims] == [
            ("amount", "200"), ("date", "2026-03-15"), ("number", "3"),
        ]


# Golden eval: (answer, source, expected_ok). Each row is a fixed
# grounded/ungrounded pair; a regression in extraction or
# normalisation flips a row and fails loudly.
GOLDEN_CASES = [
    ("Passport fee is ₹1,500.", "Fee schedule: passport 1500.", True),
    ("Passport fee is ₹2,000.", "Fee schedule: passport 1500.", False),
    ("ID card fee is 100 rupees.", "id_card: ₹100", True),
    ("Driving licence fee is ₹500.", "driver_license: 500", True),
    ("Apply by 28/02/2025.", "Last date 2025-02-28.", True),
    ("Apply by 28/02/2026.", "Last date 2025-02-28.", False),
    ("You have thirty days to appeal.", "Appeal within thirty days.", True),
    ("You have 30 days to appeal.", "Appeal within thirty days.", False),
    ("You can apply in 2026.", "Scheme started in 2025.", False),
    ("Fee ₹1,500, 2 photos.", "Fee 1500. Bring 2 photos.", True),
    ("Fee ₹1,500, 4 photos.", "Fee 1500. Bring 2 photos.", False),
]


@pytest.mark.parametrize("answer,source,expected_ok", GOLDEN_CASES)
def test_golden_citation_cases(answer, source, expected_ok):
    assert check_citations(answer, source).ok is expected_ok
