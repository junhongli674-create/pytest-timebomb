"""Work out which future moments to try."""

import calendar
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Moment:
    """A future local time to run the tests at, and what to call it."""

    label: str
    when: datetime


def add_months(start: datetime, months: int) -> datetime:
    """Move forward by whole months, using the month's last day if the day doesn't exist."""
    years, month_index = divmod(start.month - 1 + months, 12)
    year, month = start.year + years, month_index + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return start.replace(year=year, month=month, day=day)


def next_leap_day(start: datetime) -> datetime:
    """Return the first 29 February after ``start``, at the same time of day."""
    year = start.year
    while True:
        if calendar.isleap(year):
            leap_day = start.replace(year=year, month=2, day=29)
            if leap_day > start:
                return leap_day
        year += 1


def default_moments(now: datetime) -> list[Moment]:
    """Return the default moments, earliest first. ``now`` is a naive local time."""
    moments = [
        Moment("tomorrow", now + timedelta(days=1)),
        Moment("one month", add_months(now, 1)),
        Moment("one year", add_months(now, 12)),
        Moment("next 29 February", next_leap_day(now)),
    ]
    return sorted(moments, key=lambda moment: moment.when)
