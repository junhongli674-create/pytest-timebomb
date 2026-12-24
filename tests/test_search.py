"""The search, tried on pretend tests: each is a function that says if it passes at a time."""

from collections.abc import Callable, Sequence
from datetime import date, datetime, time, timedelta

import pytest

from pytest_timebomb._dates import Moment, resolve
from pytest_timebomb._search import Outcome, RunError, RunResult, search

NOW = datetime(2026, 12, 24, 9, 30)
DEFAULTS = resolve(["defaults"], NOW)[0]

PretendTest = Callable[[datetime], bool | None]
"""Returns True for a pass, False for a failure and None if pytest can't find the test."""


class PretendRunner:
    def __init__(self, tests: dict[str, PretendTest]) -> None:
        self.tests = tests
        self.runs: list[tuple[datetime, list[str]]] = []

    def __call__(self, when: datetime, tests: Sequence[str], why: str) -> RunResult:
        self.runs.append((when, list(tests)))
        result = RunResult()
        for test in tests:
            passes = self.tests[test](when)
            if passes:
                result.passed.add(test)
            elif passes is not None:
                result.failed[test] = f"failed at {when}"
        return result


def look(
    test: PretendTest, moments: Sequence[Moment] = DEFAULTS, now: datetime = NOW
) -> tuple[Outcome, PretendRunner]:
    runner = PretendRunner({"test": test})
    return search(runner, now, moments, ["test"], runner), runner


@pytest.mark.parametrize("days", [1, 2, 3, 29, 30, 31, 32, 33, 100, 364, 365, 366, 367, 700, 797])
@pytest.mark.parametrize("hour", [0, 9, 12, 23])
def test_finds_the_exact_day(days: int, hour: int) -> None:
    expiry = datetime.combine(NOW.date() + timedelta(days=days), time(hour))
    outcome, _ = look(lambda now: now < expiry)
    if expiry > DEFAULTS[-1].when:
        assert not outcome.time_bombs
        return
    (bomb,) = outcome.time_bombs
    assert bomb.fails_at.date() == expiry.date()
    assert bomb.error == f"failed at {bomb.fails_at}"
    assert not outcome.unconfirmed


def test_later_today_is_found() -> None:
    outcome, _ = look(lambda now: now < datetime(2026, 12, 24, 18))
    assert outcome.time_bombs[0].fails_at == datetime(2026, 12, 24, 23, 59)


def test_only_on_one_day() -> None:
    outcome, _ = look(lambda now: (now.month, now.day) != (2, 29))
    assert outcome.time_bombs[0].fails_at.date() == date(2028, 2, 29)


def test_only_in_the_last_minute_of_the_year() -> None:
    moments, _ = resolve(["tomorrow", "year-end"], NOW)
    outcome, _ = look(lambda now: (now + timedelta(minutes=2)).year == now.year, moments)
    assert outcome.time_bombs[0].fails_at == datetime(2026, 12, 31, 23, 59)


def test_the_second_time_an_hour_happens() -> None:
    """When clocks go back, the local time alone doesn't say which 1:30 it is."""
    second = datetime(2027, 10, 31, 1, 30, fold=1)
    moments = [Moment("before", second.replace(fold=0)), Moment("after", second)]
    outcome, runner = look(lambda now: now.fold == 0, moments)
    assert outcome.time_bombs[0].fails_at.fold == 1
    assert {when.fold for when, _ in runner.runs if when == second} == {0, 1}


def test_bombs_with_the_same_date_share_runs() -> None:
    def passes(now: datetime) -> bool:
        return now < datetime(2027, 6, 1)

    _, alone = look(passes)
    together = PretendRunner({str(number): passes for number in range(50)})
    outcome = search(together, NOW, DEFAULTS, list(together.tests), together)
    assert len(outcome.time_bombs) == 50
    assert len(together.runs) == len(alone.runs)


def test_harmless_test_costs_one_run_per_date() -> None:
    outcome, runner = look(lambda now: True)
    assert [when for when, _ in runner.runs] == [moment.when for moment in DEFAULTS]
    assert outcome == Outcome(tried=DEFAULTS)


def test_flaky_tests_are_never_reported() -> None:
    """Try every pattern of passes and failures that isn't explained by the date."""
    for pattern in range(1, 2**10):
        calls = 0

        def flaky(now: datetime, pattern: int = pattern) -> bool:
            nonlocal calls
            calls += 1
            # Fails on the first date, then follows the pattern, then always passes.
            return calls > 1 and not pattern >> (calls - 2) & 1

        outcome, _ = look(flaky, DEFAULTS[:1])
        # Being right about today and tomorrow every time can't be told from a time bomb:
        # rerun today, the end of today, then tomorrow and today twice each.
        if outcome.time_bombs:
            assert calls >= 7
        else:
            assert list(outcome.unconfirmed) == ["test"]


def test_test_that_fails_today_when_rerun() -> None:
    outcome, _ = look(lambda now: False)
    assert outcome.unconfirmed == {"test": "it didn't pass when rerun with today's date"}
    assert not outcome.time_bombs


def test_tests_that_go_missing_are_listed() -> None:
    outcome, _ = look(lambda now: True if now.year < 2027 else None)
    assert outcome.not_checked == {"test": [moment.when for moment in DEFAULTS[1:]]}


def test_keeps_what_it_can_when_a_date_breaks_everything() -> None:
    def run_or_crash(now: datetime) -> bool:
        if now.year >= 2028:
            raise RunError("crashed")
        return now < datetime(2027, 6, 1)

    outcome, _ = look(run_or_crash)
    assert outcome.time_bombs[0].fails_at.date() == date(2027, 6, 1)
    assert outcome.problem is None  # The later date was never needed.

    runner = PretendRunner({"bomb": run_or_crash, "fine": lambda now: True})
    runner.tests["fine"] = lambda now: run_or_crash(now) or True
    outcome = search(runner, NOW, DEFAULTS, ["bomb", "fine"], runner)
    assert [bomb.test for bomb in outcome.time_bombs] == ["bomb"]
    assert outcome.problem == "crashed"


def test_crash_while_confirming_reports_nothing_as_certain() -> None:
    calls = 0

    def crashes_later(now: datetime) -> bool:
        nonlocal calls
        calls += 1
        if calls == 6:
            raise RunError("crashed")
        return now < datetime(2027, 1, 10)

    outcome, _ = look(crashes_later)
    assert not outcome.time_bombs
    assert outcome.problem == "crashed"
    assert outcome.unconfirmed == {"test": "the check stopped before it could be confirmed"}
