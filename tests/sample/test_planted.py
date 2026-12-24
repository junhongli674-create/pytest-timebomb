"""Every test here passes on 20 January 2027 and fails on a later date."""

import asyncio
import email.utils
import json
import time
import unittest
from datetime import UTC, date, datetime, timedelta
from http.cookiejar import Cookie
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import shop
import time_machine
from freezegun import freeze_time

IMPORTED_AT = datetime.now()


def test_date():
    assert date.today() < date(2027, 6, 1)


def test_datetime_at_noon():
    assert datetime.now() < datetime(2027, 3, 10, 12)


def test_aware_datetime():
    assert datetime.now(UTC) < datetime(2027, 7, 7, 12, tzinfo=UTC)


def test_timestamp():
    assert time.time() < 1_800_964_800  # 26 January 2027 at noon, UTC


def test_struct_time():
    assert time.localtime()[:3] < (2027, 11, 5)


def test_module_constant():
    assert IMPORTED_AT < datetime(2027, 4, 9)


def test_constant_in_another_module():
    assert date(2027, 10, 2) > shop.OPENED_ON


def test_default_argument():
    assert shop.is_on_sale()


class TestClassAttribute:
    today = date.today()

    def test_method(self):
        assert self.today < date(2027, 2, 2)


@pytest.mark.parametrize(
    "expires", [date(2027, 2, 14), date(2027, 12, 25), date(2099, 1, 1)], ids=str
)
def test_parametrized(expires):
    assert date.today() < expires


@pytest.mark.parametrize("day", [date.today(), date.today() + timedelta(days=30)], ids=str)
def test_dates_in_ids(day):
    assert day < date(2027, 3, 1)


@pytest.mark.asyncio
async def test_async():
    await asyncio.sleep(0.001)
    assert datetime.now(UTC).date() < date(2027, 5, 20)


class TestUnittest(unittest.TestCase):
    def setUp(self):
        self.today = date.today()

    def test_method(self):
        self.assertLess(self.today, date(2027, 1, 30))

    def test_subtests(self):
        for expires in date(2027, 8, 8), date(2027, 8, 9):
            with self.subTest(expires=expires):
                self.assertLess(self.today, expires)


def test_setup(licence):
    assert licence


def test_teardown(tidy_up):
    pass


def test_data_file():
    certificate = json.loads(Path(__file__).with_name("certs").joinpath("example.json").read_text())
    assert datetime.now() < datetime.fromisoformat(certificate["not_after"])


def test_cookie():
    expires = email.utils.parsedate_to_datetime("Thu, 15 Apr 2027 12:00:00 GMT").timestamp()
    cookie = Cookie(
        0, "a", "b", None, False, "example.test", True, False, "/", True, False, expires,
        False, None, None, {},
    )  # fmt: skip
    assert not cookie.is_expired()


def test_days_left():
    assert (date(2027, 1, 31) - date.today()).days == 11


def test_kept_for_90_days():
    assert date.today() - date(2027, 1, 1) < timedelta(days=90)


def test_age():
    assert shop.age(date(2000, 7, 1)) == 26


def test_hard_coded_year():
    assert shop.copyright_line() == "(c) 2020-2027 Example"


def test_december():
    assert shop.first_of_next_month().day == 1


def test_leap_day():
    assert shop.same_day_next_year() > date.today()


def test_clock_change():
    london = ZoneInfo("Europe/London")
    today = datetime.now(london).date()
    midnight, next_midnight = (
        datetime(day.year, day.month, day.day, tzinfo=london).astimezone(UTC)
        for day in (today, today + timedelta(days=1))
    )
    assert next_midnight - midnight == timedelta(hours=24)


@freeze_time("2027-08-20")
def test_frozen_but_not_its_module():
    assert IMPORTED_AT < datetime.now()


@time_machine.travel("2027-02-10 00:00 +0000", tick=False)
def test_travels_but_not_its_module():
    assert shop.OPENED_ON <= date.today()
