"""Honest rate formatting for the analytics dashboard.

Every percentage the dashboard shows must carry its numerator and
denominator: a rate from a handful of demo conversations must never
read like a population statistic. This module is deliberately free of
pandas/streamlit imports so it can be unit-tested anywhere and reused
by both dashboard/app.py and dashboard/insights.py, which previously
computed the auth failure rate with two different denominators.
"""


def format_rate(numerator: int, denominator: int, decimals: int = 1) -> str:
    """Return '12.5% (1/8)', or an honest N/A when there is no sample.

    A zero denominator is not 0%: with no observations the rate is
    unknown, and showing 0% would flatter (or damn) the system on no
    evidence.
    """
    n = int(numerator)
    d = int(denominator)
    if d <= 0:
        return "N/A (0/0, no data)"
    return f"{n / d * 100:.{decimals}f}% ({n}/{d})"


def count_auth_outcomes(results) -> tuple[int, int, int]:
    """Count (success, failure, other) in auth audit `result` values.

    The auth_audit_log table also holds handoff rows with result
    'transferred'. Those are not authentication attempts, so they are
    counted separately as `other` and must stay out of the success /
    failure denominator everywhere (dashboard page, health checks and
    LLM insights alike).
    """
    success = failure = other = 0
    for result in results:
        if result == "success":
            success += 1
        elif result == "failure":
            failure += 1
        else:
            other += 1
    return success, failure, other
