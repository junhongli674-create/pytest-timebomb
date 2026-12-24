"""The pytest plugin: options, hooks and the report."""

# Older pytest versions don't have every type named below, so don't look them up at run time.
from __future__ import annotations

# Move the clock first: in a pytest-xdist worker, this is the earliest chance to do it.
from pytest_timebomb import _clock

_clock.start_from_env()

import sys  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from datetime import datetime  # noqa: E402

import pytest  # noqa: E402

from pytest_timebomb import _dates, _recorder, _runner  # noqa: E402

EXIT_TIME_BOMBS = 10
"""Every test passes now, but at least one fails on a later date."""

EXIT_CHECK_FAILED = 11
"""Every test passes now, but the later dates couldn't be checked."""

# Copied while plugins load, before pytest adds the test folders to it.
_SYS_PATH = list(sys.path)


def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("timebomb", "finding tests that will fail on a future date")
    group.addoption(
        "--timebomb",
        action="store_true",
        help="After the normal run, rerun the passing tests with the clock moved to future dates.",
    )


@pytest.hookimpl(trylast=True)
def pytest_configure(config: pytest.Config) -> None:
    is_worker = hasattr(config, "workerinput")
    is_rerun = any(
        isinstance(plugin, _recorder.Recorder) for plugin in config.pluginmanager.get_plugins()
    )
    if config.getoption("timebomb") and not is_worker and not is_rerun:
        config.pluginmanager.register(Finder(config), "timebomb-finder")


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """In a pytest-xdist worker of a rerun, keep only the tests the rerun is about."""
    select = getattr(config, "workerinput", {}).get(_recorder.SELECT_KEY)
    if select is not None:
        _recorder.select_items(config, items, select)


@dataclass(frozen=True)
class TimeBomb:
    """A test that passes now and fails at a later moment."""

    nodeid: str
    moment: _dates.Moment
    error: str


class Finder:
    """Notes what passes in the normal run, then looks for later dates where it fails."""

    def __init__(self, config: pytest.Config) -> None:
        self.runner = _runner.Runner(
            args=config.invocation_params.args,
            cwd=config.invocation_params.dir,
            sys_path=_SYS_PATH,
        )
        self.passed: dict[str, None] = {}
        self.not_passed: set[str] = set()
        self.time_bombs: list[TimeBomb] = []
        self.problem: str | None = None
        self.moments: list[_dates.Moment] = []

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if not report.passed:
            self.not_passed.add(report.nodeid)
        elif report.when == "call":
            self.passed[report.nodeid] = None

    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        remaining = [nodeid for nodeid in self.passed if nodeid not in self.not_passed]
        if not remaining or session.exitstatus == pytest.ExitCode.INTERRUPTED:
            return
        self.moments = _dates.default_moments(datetime.now())
        try:
            for moment in self.moments:
                result = self.runner.run(moment.when, remaining)
                for nodeid in remaining:
                    if nodeid in result.failed:
                        error = result.failed[nodeid]
                        self.time_bombs.append(TimeBomb(nodeid, moment, error))
                remaining = [nodeid for nodeid in remaining if nodeid not in result.failed]
                if not remaining:
                    break
        except _runner.RunError as error:
            self.problem = str(error)
        if session.exitstatus == pytest.ExitCode.OK:
            if self.problem:
                session.exitstatus = EXIT_CHECK_FAILED
            elif self.time_bombs:
                session.exitstatus = EXIT_TIME_BOMBS

    def pytest_terminal_summary(self, terminalreporter: pytest.TerminalReporter) -> None:
        write = terminalreporter
        write.section("time bombs")
        for bomb in self.time_bombs:
            date = bomb.moment.when.date().isoformat()
            write.line(f"{bomb.nodeid} passes now, fails on {date} ({bomb.moment.label})", red=True)
            for line in bomb.error.splitlines():
                if line.startswith("E "):
                    write.line(f"    {line}")
                    break
        if self.problem:
            write.line(f"The check for time bombs didn't finish: {self.problem}", red=True)
        elif not self.moments:
            write.line("No passing tests to check.")
        elif not self.time_bombs:
            dates = ", ".join(moment.when.date().isoformat() for moment in self.moments)
            write.line(f"None found. Dates tried: {dates}", green=True)
