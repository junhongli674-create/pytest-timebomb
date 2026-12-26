"""Run the plugin on the sample suite, and compare what it finds with what was planted."""

import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pytest_timebomb import _clock
from pytest_timebomb.plugin import EXIT_TIME_BOMBS

NOW = datetime(2027, 1, 20, 9, 30, tzinfo=UTC)

PLANTED = {
    # Each kind of clock
    "test_date": "2027-06-01",
    "test_datetime_at_noon": "2027-03-10",
    "test_aware_datetime": "2027-07-07",
    "test_timestamp": "2027-01-26",
    "test_struct_time": "2027-11-05",
    # Worked out at import time
    "test_module_constant": "2027-04-09",
    "test_constant_in_another_module": "2027-10-02",
    "test_default_argument": "2027-06-15",
    "TestClassAttribute::test_method": "2027-02-02",
    "test_planted_import.py::test_one": "2027-10-01",
    "test_planted_import.py::test_two": "2027-10-01",
    # Each kind of test
    "test_parametrized[2027-02-14]": "2027-02-14",
    "test_parametrized[2027-12-25]": "2027-12-25",
    "test_dates_in_ids[2027-01-20]": "2027-03-01",
    "test_dates_in_ids[2027-02-19]": "2027-01-30",
    "test_async": "2027-05-20",
    "TestUnittest::test_method": "2027-01-30",
    "TestUnittest::test_subtests": "2027-08-08",
    "test_setup": "2027-09-01",
    "test_teardown": "2027-09-15",
    # Dates in data, and sums with dates
    "test_data_file": "2027-05-04",
    "test_cookie": "2027-04-15",
    "test_days_left": "2027-01-21",
    "test_kept_for_90_days": "2027-04-01",
    "test_age": "2027-07-01",
    "test_hard_coded_year": "2028-01-01",
    "test_december": "2027-12-01",
    "test_leap_day": "2028-02-29",
    "test_clock_change": "2027-03-28",
    # Frozen, but with something worked out before that
    "test_frozen_but_not_its_module": "2027-08-20",
    "test_travels_but_not_its_module": "2027-02-11",
}


KNOWN_LIMITS = {
    # The README explains these. It first fails on 29 January, but passes on some later dates.
    "test_wrong_first_date_because_it_fails_on_and_off": "2027-10-31",
}


@pytest.mark.parametrize("extra", [(), ("-n3",)], ids=["plain", "xdist"])
def test_finds_exactly_what_was_planted(tmp_path: Path, extra: tuple[str, ...]) -> None:
    folder = tmp_path / "sample"
    shutil.copytree(Path(__file__).with_name("sample"), folder)
    folder.joinpath("pytest.ini").write_text(
        "[pytest]\nasyncio_default_fixture_loop_scope = function\n", encoding="utf-8"
    )
    env = os.environ.copy()
    env.pop("GITHUB_ACTIONS", None)
    env.pop("GITHUB_STEP_SUMMARY", None)
    env |= {_clock.ENV_VAR: repr(NOW.timestamp()), "TZ": "UTC"}
    dates = ("--timebomb-at=defaults", "--timebomb-at=year-end", "--timebomb-at=dst:Europe/London")
    done = subprocess.run(
        [sys.executable, "-m", "pytest", *dates, "--timebomb-json=out.json", *extra],
        cwd=folder,
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    assert done.returncode == EXIT_TIME_BOMBS, done.stdout[-3000:] + done.stderr[-3000:]

    data = json.loads(folder.joinpath("out.json").read_text(encoding="utf-8"))
    found = {short_name(bomb["test"]): bomb["first_fails_on"] for bomb in data["time_bombs"]}
    assert found == PLANTED | KNOWN_LIMITS
    assert (data["finished"], data["unconfirmed"], data["not_checked"]) == (True, [], [])


def short_name(test: str) -> str:
    return test if test.startswith("test_planted_import") else test.split("::", 1)[1]
