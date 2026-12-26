"""
Centralized logging configuration with PII redaction.

All modules should use:
    from agent.logging_config import get_logger
    logger = get_logger(__name__)

The PII filter automatically masks sensitive data (Aadhaar, PAN,
Indian mobile, DOB) before it reaches log output — even if a
developer accidentally logs it. Masking rules live in
agent.tools.pii.redact_pii; this filter only applies them.
"""

# Author: Praveen Kumar Jayswal

import logging
import sys

from agent.tools.pii import redact_pii


# Author: Praveen Kumar Jayswal — PIIRedactionFilter intercepts log records
class PIIRedactionFilter(logging.Filter):
    """Intercepts log records and masks personal data before output."""

    # Author: Praveen Kumar Jayswal — redact via agent.tools.pii recognisers
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_pii(record.msg)
        if record.args:
            # Strings and containers/exceptions (rendered via %s) are
            # redacted; numbers/bools/None keep their type so %d/%f
            # formatting still works.
            record.args = tuple(
                a
                if a is None or isinstance(a, (int, float, bool))
                else redact_pii(str(a))
                for a in record.args
            )
        return True


# Author: Praveen Kumar Jayswal — logger factory with PII redaction filter attached
def get_logger(name: str) -> logging.Logger:
    """Get a logger with PII redaction filter attached.

    Args:
        name: Module name, typically __name__.

    Returns:
        Configured logger instance.
    """
    logger = logging.getLogger(name)

    if not logger.handlers:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        pii_filter = PIIRedactionFilter()

        # Console handler
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(formatter)
        console.addFilter(pii_filter)
        logger.addHandler(console)

        # File handler
        file_handler = logging.FileHandler("data/agent.log", encoding="utf-8")
        file_handler.setFormatter(formatter)
        file_handler.addFilter(pii_filter)
        logger.addHandler(file_handler)

        logger.setLevel(logging.INFO)

    return logger
