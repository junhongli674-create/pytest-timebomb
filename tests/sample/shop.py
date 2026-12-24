"""The code being tested."""

from datetime import date, datetime

OPENED_ON = date.today()
SALE_ENDS = date(2027, 6, 14)


def is_on_sale(today=date.today()):  # noqa: B008 (worked out at import time, on purpose)
    return today <= SALE_ENDS


def age(born: date) -> int:
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def copyright_line() -> str:
    return f"(c) 2020-{datetime.now():%Y} Example"


def first_of_next_month() -> date:
    today = date.today()
    return date(today.year, today.month + 1, 1)


def same_day_next_year() -> date:
    today = date.today()
    return today.replace(year=today.year + 1)
