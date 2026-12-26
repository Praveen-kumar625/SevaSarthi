"""
Citation gate: numeric claims in an answer must appear in the source.

Pattern adapted from research on grounded-answer evaluation (extract
checkable claims, normalise, require source support; golden cases in
tests); all code here is original. Pure Python, no I/O, no LLM.

A claim is a fee/amount, a date, or a bare number (incl. percent).
Claims are compared after normalisation, so "₹1,500" in an answer is
supported by "1500" in a source, while "₹500" is NOT supported by a
source that only says "1500" (no substring matching).

Limits, by design:
- Digit claims only. Numbers written as words ("paanch sau rupaye",
  the spoken/TTS style) are not checked, so this gate suits text
  answers and offline evaluation, not the voice reply path as-is.
- Support means "the same value appears in the source", not that the
  sentence around it is correct. It catches invented fees/dates, not
  every hallucination.
"""

# Author: Praveen Kumar Jayswal

import re
from dataclasses import dataclass
from datetime import date
from typing import Iterable

_MONTHS = {
    name: i + 1
    for i, name in enumerate(
        (
            "january", "february", "march", "april", "may", "june",
            "july", "august", "september", "october", "november",
            "december",
        )
    )
}
_MONTH_ALT = "|".join(_MONTHS)

_AMOUNT_RE = re.compile(
    r"(?:₹|Rs\.?|INR)\s*\d[\d,]*(?:\.\d+)?"
    r"|\d[\d,]*(?:\.\d+)?\s*(?:rupees|rupaye|INR)\b",
    re.IGNORECASE,
)
_DATE_RES = (
    # DD/MM/YYYY, DD-MM-YYYY, DD.MM.YYYY (Indian day-first order)
    re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\b"),
    # YYYY-MM-DD
    re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"),
    # 15 March 2026
    re.compile(rf"\b(\d{{1,2}})\s+({_MONTH_ALT})\s+(\d{{4}})\b", re.IGNORECASE),
    # March 15, 2026
    re.compile(rf"\b({_MONTH_ALT})\s+(\d{{1,2}}),?\s+(\d{{4}})\b", re.IGNORECASE),
)
_NUMBER_RE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?\s*(?:%|percent)?(?![\w])")


@dataclass(frozen=True)
class Claim:
    kind: str  # "amount" | "date" | "number"
    text: str  # as it appears in the answer
    normalized: str  # canonical form compared against the source


@dataclass(frozen=True)
class CitationReport:
    ok: bool
    checked: int  # claims found in the answer
    unsupported: tuple[Claim, ...]  # claims with no source support


def _canonical_number(raw: str) -> str:
    value = float(raw.replace(",", ""))
    return str(int(value)) if value == int(value) else str(value)


def _canonical_date(year: int, month: int, day: int) -> str | None:
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def extract_claims(text: str) -> list[Claim]:
    """Extract amount/date/number claims; amounts and dates win spans."""
    claimed: list[tuple[int, int, Claim]] = []

    for match in _AMOUNT_RE.finditer(text):
        digits = re.search(r"\d[\d,]*(?:\.\d+)?", match.group())
        claimed.append(
            (match.start(), match.end(),
             Claim("amount", match.group(), _canonical_number(digits.group())))
        )

    for pattern in _DATE_RES:
        for match in pattern.finditer(text):
            groups = match.groups()
            if groups[0].isalpha():  # March 15, 2026
                normalized = _canonical_date(
                    int(groups[2]), _MONTHS[groups[0].lower()], int(groups[1])
                )
            elif len(groups[0]) == 4:  # YYYY-MM-DD
                normalized = _canonical_date(
                    int(groups[0]), int(groups[1]), int(groups[2])
                )
            elif groups[1].isalpha():  # 15 March 2026
                normalized = _canonical_date(
                    int(groups[2]), _MONTHS[groups[1].lower()], int(groups[0])
                )
            else:  # DD/MM/YYYY
                normalized = _canonical_date(
                    int(groups[2]), int(groups[1]), int(groups[0])
                )
            if normalized is not None:
                claimed.append(
                    (match.start(), match.end(),
                     Claim("date", match.group(), normalized))
                )

    def overlaps(start: int, end: int) -> bool:
        return any(start < c_end and c_start < end
                   for c_start, c_end, _ in claimed)

    for match in _NUMBER_RE.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        raw = match.group().strip()
        percent = "%" in raw or "percent" in raw.lower()
        digits = re.search(r"\d[\d,]*(?:\.\d+)?", raw)
        normalized = _canonical_number(digits.group())
        if percent:
            normalized += "%"
        claimed.append(
            (match.start(), match.end(), Claim("number", raw, normalized))
        )

    return [claim for _, _, claim in sorted(claimed)]


def check_citations(
    answer: str, sources: str | Iterable[str]
) -> CitationReport:
    """Flag answer claims whose value appears in no source text.

    `sources` is one source string or an iterable of retrieved chunks.
    An answer with no numeric claims passes; any claim with empty
    sources is unsupported.
    """
    if isinstance(sources, str):
        sources = [sources]
    supported = {
        claim.normalized
        for source in sources
        for claim in extract_claims(source)
    }
    claims = extract_claims(answer)
    unsupported = tuple(c for c in claims if c.normalized not in supported)
    return CitationReport(
        ok=not unsupported, checked=len(claims), unsupported=unsupported
    )
