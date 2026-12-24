from datetime import datetime

import pytest

from pytest_timebomb._dates import add_months, default_moments, next_leap_day


@pytest.mark.parametrize(
    ("start", "months", "expected"),
    [
        (datetime(2026, 12, 24, 9), 1, datetime(2027, 1, 24, 9)),
        (datetime(2027, 1, 31), 1, datetime(2027, 2, 28)),
        (datetime(2028, 1, 31), 1, datetime(2028, 2, 29)),
        (datetime(2028, 2, 29), 12, datetime(2029, 2, 28)),
        (datetime(2026, 11, 30), 1, datetime(2026, 12, 30)),
    ],
)
def test_add_months(start: datetime, months: int, expected: datetime) -> None:
    assert add_months(start, months) == expected


@pytest.mark.parametrize(
    ("start", "expected"),
    [
        (datetime(2026, 12, 24, 9), datetime(2028, 2, 29, 9)),
        (datetime(2028, 2, 28, 9), datetime(2028, 2, 29, 9)),
        (datetime(2028, 2, 29, 9), datetime(2032, 2, 29, 9)),
        (datetime(2096, 3, 1), datetime(2104, 2, 29)),
    ],
)
def test_next_leap_day(start: datetime, expected: datetime) -> None:
    assert next_leap_day(start) == expected


def test_default_moments_are_in_date_order() -> None:
    moments = default_moments(datetime(2028, 2, 27, 9))
    assert [(moment.label, moment.when) for moment in moments] == [
        ("tomorrow", datetime(2028, 2, 28, 9)),
        ("next 29 February", datetime(2028, 2, 29, 9)),
        ("one month", datetime(2028, 3, 27, 9)),
        ("one year", datetime(2029, 2, 27, 9)),
    ]
