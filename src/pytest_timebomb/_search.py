"""Find which tests fail later, find the first date for each, and rule out flaky ones.

Nothing here knows about pytest: ``run`` does the work, which makes this easy to test.
"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from pytest_timebomb._dates import Moment

DAY = timedelta(days=1)


class RunError(Exception):
    """A rerun didn't finish, so its results can't be used."""


@dataclass
class RunResult:
    """What happened to each test in one rerun."""

    passed: set[str] = field(default_factory=set)
    failed: dict[str, str] = field(default_factory=dict)
    """Test ID to error text."""
    skipped: set[str] = field(default_factory=set)
    """Tests that were found but neither passed nor failed."""
    start_error: str = ""
    """The last output of a pytest that couldn't start, so that every test counts as failed."""

    def saw(self, test: str) -> bool:
        return test in self.passed or test in self.failed or test in self.skipped


@dataclass
class TimeBomb:
    """A test that passes now and fails at a later moment."""

    test: str
    found_by: Moment
    fails_at: datetime
    """The earliest moment it was seen to fail, as a naive local time."""
    error: str


@dataclass
class Outcome:
    """Everything the search found out."""

    tried: list[Moment] = field(default_factory=list)
    time_bombs: list[TimeBomb] = field(default_factory=list)
    unconfirmed: dict[str, str] = field(default_factory=dict)
    """Tests that failed on a later date but aren't being reported, and why not."""
    not_checked: dict[str, list[datetime]] = field(default_factory=dict)
    """Tests that a rerun couldn't find, and on which dates."""
    problem: str | None = None
    """Why the search stopped early, if it did."""


@dataclass
class _Suspect:
    """A test that failed at one of the chosen moments.

    The dates between the last pass and the failure are numbered by how many whole days
    they come before the failure. Number 0 fails, and number ``passes`` is known or assumed to pass.
    """

    bomb: TimeBomb
    good: datetime
    fails: int = 0
    passes: int = field(init=False)

    def __post_init__(self) -> None:
        self.bad = self.bomb.fails_at
        # The last pass itself comes after every date in between.
        self.passes = 1 + max(0, (self.bad - self.good - timedelta(microseconds=1)) // DAY)
        self.good_number = self.passes

    def date(self, number: int) -> datetime:
        if number == self.good_number:
            return self.good
        # Adding even zero days would lose the fold, which matters when clocks go back.
        return self.bad - number * DAY if number else self.bad


Run = Callable[[datetime, Sequence[str], str], RunResult]
"""Run some tests at a moment. The last argument says why, to show the user."""


def search(
    run: Run, now: datetime, moments: Iterable[Moment], tests: Sequence[str], run_moving_files: Run
) -> Outcome:
    """Look for tests that pass at ``now`` and fail at one of the moments.

    ``run_moving_files`` does the same as ``run``, but the dates on new files move as well.
    """
    outcome = Outcome()
    suspects: dict[str, _Suspect] = {}
    try:
        _try_moments(run, now, moments, tests, outcome, suspects)
    except RunError as error:
        outcome.problem = str(error)
    if not suspects:
        return outcome

    try:
        _keep_passing_now(run, now, suspects, outcome)
        _bisect(run, suspects)
        _check_end_of_day(run, suspects)
        # Repeat each result twice, on the failing date and today, before it's believed.
        _keep_failing_later(run, suspects, outcome, "it didn't fail again on the same date")
        _keep_passing_now(run, now, suspects, outcome)
        _keep_failing_later(
            run_moving_files,
            suspects,
            outcome,
            "it didn't fail when the dates on new files were moved too",
        )
        _keep_passing_now(run, now, suspects, outcome)
    except RunError as error:
        outcome.problem = outcome.problem or str(error)
        for test in suspects:
            outcome.unconfirmed[test] = "the check stopped before it could be confirmed"
        return outcome

    outcome.time_bombs = sorted(
        (suspect.bomb for suspect in suspects.values()), key=lambda bomb: bomb.fails_at.timestamp()
    )
    return outcome


def _try_moments(
    run: Run,
    now: datetime,
    moments: Iterable[Moment],
    tests: Sequence[str],
    outcome: Outcome,
    suspects: dict[str, _Suspect],
) -> None:
    """Run every test at each moment, until it fails."""
    last_pass = dict.fromkeys(tests, now)
    for moment in moments:
        remaining = [test for test in tests if test not in suspects]
        if not remaining:
            break
        result = run(moment.when, remaining, moment.label)
        outcome.tried.append(moment)
        for test in remaining:
            if test in result.failed:
                bomb = TimeBomb(test, moment, moment.when, result.failed[test])
                suspects[test] = _Suspect(bomb, last_pass[test])
            elif result.saw(test):
                last_pass[test] = moment.when
            else:
                outcome.not_checked.setdefault(test, []).append(moment.when)


def _group(dates: Iterable[tuple[datetime, str]]) -> list[tuple[datetime, list[str]]]:
    """Put tests that need the same moment together, so that they share a run."""
    groups: dict[tuple[datetime, int], list[str]] = defaultdict(list)
    for when, test in dates:
        groups[when, when.fold].append(test)
    return [(when.replace(fold=fold), tests) for (when, fold), tests in sorted(groups.items())]


def _bisect(run: Run, suspects: dict[str, _Suspect]) -> None:
    """Narrow each suspect down to two neighbouring days: one that passes, one that fails."""
    while unsettled := {
        test: (suspect.passes + suspect.fails) // 2
        for test, suspect in suspects.items()
        if suspect.passes - suspect.fails > 1
    }:
        dates = ((suspects[test].date(number), test) for test, number in unsettled.items())
        for when, tests in _group(dates):
            result = run(when, tests, "looking for the first date")
            for test in tests:
                if test in result.failed:
                    suspects[test].fails = unsettled[test]
                else:
                    suspects[test].passes = unsettled[test]
    for suspect in suspects.values():
        suspect.bomb.fails_at = suspect.date(suspect.fails)


def _check_end_of_day(run: Run, suspects: dict[str, _Suspect]) -> None:
    """See whether each suspect already fails late on the last day that seemed to pass.

    Something that expires at noon passes at nine in the morning on the day it expires.
    """
    dates = []
    for test, suspect in suspects.items():
        last_pass = suspect.date(suspect.passes)
        end_of_day = datetime.combine(last_pass, time(23, 59))
        if last_pass < end_of_day < suspect.bomb.fails_at:
            dates.append((end_of_day, test))
    for when, tests in _group(dates):
        result = run(when, tests, "looking for the first date")
        for test in tests:
            if test in result.failed:
                suspects[test].bomb.fails_at = when


def _drop(suspects: dict[str, _Suspect], outcome: Outcome, test: str, reason: str) -> None:
    outcome.unconfirmed[test] = reason
    del suspects[test]


def _keep_failing_later(
    run: Run, suspects: dict[str, _Suspect], outcome: Outcome, reason: str
) -> None:
    """Drop suspects that don't fail again on their date."""
    for when, tests in _group((s.bomb.fails_at, test) for test, s in suspects.items()):
        result = run(when, tests, "confirming")
        for test in tests:
            if test in result.failed:
                suspects[test].bomb.error = result.failed[test]
            else:
                _drop(suspects, outcome, test, reason)


def _keep_passing_now(
    run: Run, now: datetime, suspects: dict[str, _Suspect], outcome: Outcome
) -> None:
    """Drop suspects that don't pass again today."""
    if not suspects:
        return
    result = run(now, list(suspects), "confirming that today still passes")
    if result.start_error:
        raise RunError(
            "pytest can't start a second time, even with today's date. Its last output was:\n"
            f"{result.start_error}"
        )
    for test in list(suspects):
        if test not in result.passed:
            _drop(suspects, outcome, test, "it didn't pass when rerun with today's date")
