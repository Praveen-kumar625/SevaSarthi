"""
Date parser for voice input.

Handles the many ways Indian callers say dates:
- "15/03/1990" (standard format)
- "15.03.1990" (dot format)
- "15-03-1990" (dash format)
- "15 मार्च 1990" / "15 March 1990" (Hindi or English month name)
- "15 March 1990" (English month name)
- "bin dokuz yüz doksan" style spoken years are handled by STT
- "1990 मार्च 15" / "1990 March 15" (reversed order)

All outputs normalized to DD/MM/YYYY for database matching.
"""

# Author: Praveen Kumar Jayswal

import re

# Hindi month names — Devanagari script and common Latin transliterations
HINDI_MONTHS = {
    # January
    "जनवरी": "01", "janwari": "01", "january": "01",
    # February
    "फरवरी": "02", "farvari": "02", "february": "02",
    # March
    "मार्च": "03", "march": "03", "marc": "03",
    # April
    "अप्रैल": "04", "aprail": "04", "april": "04",
    # May
    "मई": "05", "mai": "05", "may": "05",
    # June
    "जून": "06", "june": "06", "jun": "06",
    # July
    "जुलाई": "07", "julai": "07", "july": "07",
    # August
    "अगस्त": "08", "agast": "08", "august": "08",
    # September
    "सितंबर": "09", "sitambar": "09", "september": "09",
    # October
    "अक्टूबर": "10", "aktubar": "10", "october": "10",
    # November
    "नवंबर": "11", "navambar": "11", "november": "11",
    # December
    "दिसंबर": "12", "disambar": "12", "december": "12",
}

# Author: Praveen Kumar Jayswal — combined Hindi (Devanagari + transliteration) + English month map
ALL_MONTHS = dict(HINDI_MONTHS)


# Author: Praveen Kumar Jayswal — parse voice/transcribed date into DD/MM/YYYY
def normalize_date(raw_input: str) -> tuple[str | None, str]:
    """Parse a date from voice input into DD/MM/YYYY format.

    Args:
        raw_input: Date as spoken or transcribed by STT.

    Returns:
        Tuple of (normalized_date or None, error_message).
        If successful, error_message is empty.
    """
    text = raw_input.strip().lower()

    # Strip ordinal suffixes: 15th → 15, 1st → 1, 2nd → 2, 3rd → 3
    text = re.sub(r'(\d+)(st|nd|rd|th)\b', r'\1', text)

    # Pattern 1: DD/MM/YYYY or DD.MM.YYYY or DD-MM-YYYY
    numeric_match = re.match(r'(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})', text)
    if numeric_match:
        day, month, year = numeric_match.groups()
        return f"{int(day):02d}/{int(month):02d}/{year}", ""

    # Pattern 2: "15 मार्च 1990" or "15 March 1990" (day month year)
    named_match = re.match(r'(\d{1,2})\s+(\w+)\s+(\d{4})', text)
    if named_match:
        day, month_name, year = named_match.groups()
        month_num = ALL_MONTHS.get(month_name)
        if month_num:
            return f"{int(day):02d}/{month_num}/{year}", ""

    # Pattern 3: "March 15, 1990" or "March 15 1990" (month day year)
    en_match = re.match(r'(\w+)\s+(\d{1,2}),?\s+(\d{4})', text)
    if en_match:
        month_name, day, year = en_match.groups()
        month_num = ALL_MONTHS.get(month_name)
        if month_num:
            return f"{int(day):02d}/{month_num}/{year}", ""

    # Pattern 4: "1990 मार्च 15" / "1990 March 15" (reversed)
    rev_match = re.match(r'(\d{4})\s+(\w+)\s+(\d{1,2})', text)
    if rev_match:
        year, month_name, day = rev_match.groups()
        month_num = ALL_MONTHS.get(month_name)
        if month_num:
            return f"{int(day):02d}/{month_num}/{year}", ""

    # Pattern 5: YYYY-MM-DD (ISO format)
    iso_match = re.match(r'(\d{4})[/.\-](\d{1,2})[/.\-](\d{1,2})', text)
    if iso_match:
        year, month, day = iso_match.groups()
        return f"{int(day):02d}/{int(month):02d}/{year}", ""

    # Author: Praveen Kumar Jayswal — bilingual error message (Hindi + English-friendly)
    return None, ("तारीख का प्रारूप समझ नहीं आया। कृपया दिन/महीना/वर्ष के रूप में कहें (उदाहरण: 15/03/1990). "
                  "Could not understand the date format. Please say day/month/year (e.g., 15/03/1990).")
