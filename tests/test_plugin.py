"""End-to-end tests: each one runs pytest on a small project, as a user would."""

from datetime import date, datetime, timedelta

import pytest

from pytest_timebomb._dates import default_moments
from pytest_timebomb.plugin import EXIT_CHECK_FAILED, EXIT_TIME_BOMBS

# Far enough away to pass now, tomorrow and in a month, and to fail in a year.
EXPIRY = date.today() + timedelta(days=100)

SUITE = f"""
from datetime import date, datetime

IMPORTED_ON = date.today()
EXPIRY = date({EXPIRY.year}, {EXPIRY.month}, {EXPIRY.day})

def test_expires():
    assert date.today() < EXPIRY

def test_expires_using_import_time():
    assert IMPORTED_ON < EXPIRY

def test_harmless():
    assert datetime.now().year >= 2026
"""


def run(pytester: pytest.Pytester, *args: str) -> pytest.RunResult:
    return pytester.runpytest_subprocess(*args)


def test_does_nothing_unless_asked(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(SUITE)
    result = run(pytester)
    assert result.ret == 0
    result.stdout.no_fnmatch_line("*time bombs*")


@pytest.mark.parametrize("extra", [(), ("-n2",)], ids=["plain", "xdist"])
def test_finds_time_bombs(pytester: pytest.Pytester, extra: tuple[str, ...]) -> None:
    pytester.makepyfile(test_suite=SUITE)
    result = run(pytester, "--timebomb", *extra)
    assert result.ret == EXIT_TIME_BOMBS
    # Usually "one year", but a 29 February can come first.
    first = next(m for m in default_moments(datetime.now()) if m.when.date() >= EXPIRY)
    found = f"passes now, fails on {first.when.date()} ({first.label})"
    result.assert_outcomes(passed=3)
    result.stdout.fnmatch_lines_random(
        [
            f"test_suite.py::test_expires {found}",
            f"test_suite.py::test_expires_using_import_time {found}",
        ]
    )
    result.stdout.no_fnmatch_line("*test_harmless passes now*")


def test_clock_moves_before_conftest_is_imported(pytester: pytest.Pytester) -> None:
    pytester.makeconftest("from datetime import date\nSTARTED = date.today()")
    pytester.makepyfile(
        f"""
        from datetime import date
        from conftest import STARTED

        def test_conftest_date():
            assert STARTED < date({EXPIRY.year}, {EXPIRY.month}, {EXPIRY.day})
        """
    )
    result = run(pytester, "--timebomb")
    assert result.ret == EXIT_TIME_BOMBS
    result.stdout.fnmatch_lines(["*::test_conftest_date passes now, fails on *"])


def test_file_that_cannot_be_imported_later(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        f"""
        from datetime import date

        if date.today() >= date({EXPIRY.year}, {EXPIRY.month}, {EXPIRY.day}):
            raise RuntimeError("licence expired")

        def test_anything():
            pass
        """
    )
    result = run(pytester, "--timebomb")
    assert result.ret == EXIT_TIME_BOMBS
    result.stdout.fnmatch_lines(["*::test_anything passes now, fails on *", "*licence expired*"])


def test_harmless_suite(pytester: pytest.Pytester) -> None:
    pytester.makepyfile("def test_fine(): pass")
    result = run(pytester, "--timebomb")
    assert result.ret == 0
    result.stdout.fnmatch_lines(["None found. Dates tried: *"])


def test_test_that_already_fails_is_not_a_time_bomb(pytester: pytest.Pytester) -> None:
    pytester.makepyfile("def test_fine(): pass\ndef test_broken(): assert False")
    result = run(pytester, "--timebomb")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.stdout.no_fnmatch_line("*passes now*")


def test_says_so_when_a_rerun_crashes(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        f"""
        import os
        from datetime import date

        def test_kills_python_later():
            if date.today() >= date({EXPIRY.year}, {EXPIRY.month}, {EXPIRY.day}):
                os._exit(3)
        """
    )
    result = run(pytester, "--timebomb")
    assert result.ret == EXIT_CHECK_FAILED
    result.stdout.fnmatch_lines(["The check for time bombs didn't finish: *"])


def test_maxfail_does_not_hide_later_failures(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(SUITE)
    result = run(pytester, "--timebomb", "-x")
    assert result.ret == EXIT_TIME_BOMBS
    result.stdout.fnmatch_lines_random(
        ["*::test_expires passes now*", "*::test_expires_using_import_time passes now*"]
    )
