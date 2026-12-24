"""None of these is a time bomb."""

import asyncio
import logging
import tempfile
import threading
import time
import unittest
import uuid
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
import shop
import time_machine
from freezegun import freeze_time

IMPORTED_AT = datetime.now()
IMPORTED_AT_MONOTONIC = time.monotonic()


def test_relative_date():
    assert date.today() < date.today() + timedelta(days=1)


def test_far_future():
    assert date.today() < date(2999, 1, 1)


def test_past():
    assert datetime(2020, 1, 1) < datetime.now()


def test_fixed_dates_only():
    assert (date(2028, 3, 1) - date(2028, 2, 28)).days == 2


def test_round_trip():
    now = datetime.now(UTC)
    assert datetime.fromisoformat(now.isoformat()) == now
    assert datetime.fromtimestamp(now.timestamp(), ZoneInfo("Asia/Tokyo")) == now


def test_import_was_recent():
    assert timedelta(0) <= datetime.now() - IMPORTED_AT < timedelta(hours=1)
    assert 0 <= time.monotonic() - IMPORTED_AT_MONOTONIC < 3600


def test_clocks_agree():
    assert abs(time.time() - datetime.now().timestamp()) < 5
    assert abs(time.time_ns() / 1e9 - time.time()) < 5
    assert abs(datetime.now(UTC).timestamp() - time.time()) < 5
    assert time.strftime("%Y") == str(date.today().year)


def test_sleep():
    before, monotonic = time.time(), time.monotonic()
    time.sleep(0.01)
    assert 0 < time.time() - before < 60
    assert 0 < time.monotonic() - monotonic < 60


def test_wait_with_timeout():
    assert not threading.Event().wait(0.01)


@pytest.mark.asyncio
async def test_async_timeout():
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(asyncio.sleep(30), 0.01)


def test_log_record(caplog):
    logging.getLogger("shop").warning("hello")
    assert abs(caplog.records[0].created - time.time()) < 60


def test_zip_with_todays_date(tmp_path):
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as archive:
        archive.writestr("a.txt", "a")
        assert archive.getinfo("a.txt").date_time[0] == date.today().year


def test_uuid():
    assert uuid.uuid1() != uuid.uuid1()


def test_temporary_file():
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder, "a.txt")
        file.write_text("a")
        assert file.stat().st_size == 1


@freeze_time("2026-05-05")
def test_freezegun_decorator():
    assert date.today() == date(2026, 5, 5)
    assert shop.copyright_line() == "(c) 2020-2026 Example"


def test_freezegun_context_manager():
    with freeze_time("2026-05-05 12:00", tick=True) as frozen:
        assert datetime.now().hour == 12
        frozen.move_to("2030-01-01")
        assert date.today() == date(2030, 1, 1)
    assert date.today() >= date(2027, 1, 20)


@freeze_time("2026-05-05")
class TestFreezegunClass:
    def test_method(self):
        assert shop.age(date(2000, 5, 5)) == 26


@freeze_time("2026-05-05")
class TestFreezegunUnittest(unittest.TestCase):
    def test_method(self):
        self.assertEqual(date.today(), date(2026, 5, 5))


@time_machine.travel(datetime(2026, 5, 5, 12, tzinfo=UTC), tick=False)
def test_time_machine_decorator():
    assert time.time() == datetime(2026, 5, 5, 12, tzinfo=UTC).timestamp()


def test_time_machine_fixture(time_machine):
    time_machine.move_to(datetime(2026, 5, 5, 12, tzinfo=UTC))
    assert date.today() == date(2026, 5, 5)


def test_mocked_date():
    with mock.patch.object(shop, "date", mock.Mock(wraps=date)) as fake:
        fake.today.return_value = date(2026, 5, 5)
        assert shop.age(date(2000, 5, 6)) == 25


def test_monkeypatched_time(monkeypatch):
    monkeypatch.setattr(time, "time", lambda: 1_000.0)
    assert time.time() == 1_000


@pytest.mark.parametrize("days", [1, 30, 365])
def test_parametrized(days):
    assert datetime.now() + timedelta(days=days) > datetime.now()


@pytest.mark.parametrize("day", [date.today()], ids=str)
def test_today_in_id(day):
    assert day <= date.today()


@pytest.mark.skipif(date.today() >= date(2027, 6, 1), reason="only needed until June")
def test_skipped_later():
    assert date.today() < date(2027, 6, 1)


@pytest.mark.xfail(date.today() >= date(2027, 6, 1), reason="known")
def test_expected_to_fail_later():
    assert date.today() < date(2027, 6, 1)


@pytest.mark.xfail(reason="already fails")
def test_expected_to_fail_now():
    assert date.today() > date(2099, 1, 1)
