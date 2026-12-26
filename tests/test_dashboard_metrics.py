"""Unit tests for dashboard/metrics.py honest-rate helpers.

Pure stdlib: dashboard.metrics imports no pandas/streamlit, so these
run even where the dashboard dependencies are not installed.
"""

from dashboard.metrics import count_auth_outcomes, format_rate


def test_format_rate_shows_numerator_and_denominator():
    assert format_rate(1, 8) == "12.5% (1/8)"
    assert format_rate(3, 3) == "100.0% (3/3)"
    assert format_rate(0, 5) == "0.0% (0/5)"


def test_format_rate_decimals():
    assert format_rate(1, 3, decimals=0) == "33% (1/3)"
    assert format_rate(2, 3, decimals=2) == "66.67% (2/3)"


def test_format_rate_zero_denominator_is_na_not_zero_percent():
    # No observations means the rate is unknown, never a flattering 0%.
    assert format_rate(0, 0) == "N/A (0/0, no data)"


def test_count_auth_outcomes_excludes_transferred_from_denominator():
    results = ["success", "failure", "transferred", "success", "transferred"]
    success, failure, other = count_auth_outcomes(results)
    assert (success, failure, other) == (2, 1, 2)
    # Failure rate denominator is success + failure only: 1/3, not 1/5.
    assert format_rate(failure, success + failure) == "33.3% (1/3)"


def test_count_auth_outcomes_empty():
    assert count_auth_outcomes([]) == (0, 0, 0)
