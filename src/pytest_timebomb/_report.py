"""Show the results: in the terminal, as JSON, and as notes on GitHub."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from pytest_timebomb._search import Outcome, TimeBomb

JSON_FORMAT = 1
"""Goes up if a change to the JSON file could break something that reads it."""


@dataclass
class TestInfo:
    """What the normal run told us about a test."""

    __test__ = False  # Not a test, whatever its name says.

    file: str
    """Relative to pytest's root folder."""
    line: int | None
    accepted: str | None
    """The reason given to the timebomb_ok marker. Empty if it was left out."""


@dataclass
class Report:
    """Everything there is to say at the end."""

    now: datetime
    rootpath: Path
    tests: dict[str, TestInfo] = field(default_factory=dict)
    outcome: Outcome = field(default_factory=Outcome)
    past_dates: list[str] = field(default_factory=list)
    reruns: int = 0
    seconds: float = 0

    @property
    def time_bombs(self) -> list[TimeBomb]:
        """The ones that nobody has accepted."""
        return [bomb for bomb in self.outcome.time_bombs if not self.tests[bomb.test].accepted]

    @property
    def accepted(self) -> list[TimeBomb]:
        return [bomb for bomb in self.outcome.time_bombs if self.tests[bomb.test].accepted]

    def write_terminal(self, terminal: pytest.TerminalReporter) -> None:
        terminal.section("time bombs")
        outcome = self.outcome
        for bomb in self.time_bombs:
            terminal.write_line(f"{bomb.test} {_headline(bomb)}", red=True)
            terminal.write_line(f"    clock at {_minute(bomb.fails_at)}: {main_error(bomb.error)}")
            if self.tests[bomb.test].accepted == "":
                terminal.write_line(
                    "    Its timebomb_ok marker is ignored because it has no reason."
                )
        for bomb in self.accepted:
            reason = self.tests[bomb.test].accepted
            terminal.write_line(f"{bomb.test} {_headline(bomb)}. Accepted: {reason}", yellow=True)

        for test, why in outcome.unconfirmed.items():
            terminal.write_line(
                f"{test} failed on a later date, but isn't reported: {why}", yellow=True
            )
        for test, dates in outcome.not_checked.items():
            days = _join_dates(dates)
            terminal.write_line(
                f"{test} couldn't be checked: pytest didn't find it on {days}", yellow=True
            )
        for spec in self.past_dates:
            terminal.write_line(f"{spec} has gone by, so it wasn't tried", yellow=True)

        if outcome.problem:
            terminal.write_line(
                f"The check for time bombs didn't finish: {outcome.problem}", red=True
            )
        elif not self.tests:
            terminal.write_line("No passing tests to check.")
        else:
            count = len(self.time_bombs)
            found = f"{count} found" if count else "None found"
            dates_tried = _join_dates([moment.when for moment in outcome.tried])
            terminal.write_line(
                f"{found}. Dates tried: {dates_tried}. "
                f"{self.reruns} reruns took {self.seconds:.1f}s",
                green=not count,
                red=bool(count),
            )

    def write_annotations(self, terminal: pytest.TerminalReporter) -> None:
        """Ask GitHub Actions to show each time bomb next to its test."""
        workspace = Path(os.environ.get("GITHUB_WORKSPACE") or self.rootpath)
        terminal.ensure_newline()
        for bomb in self.time_bombs:
            info = self.tests[bomb.test]
            path = self.rootpath / info.file
            if path.is_relative_to(workspace):
                path = path.relative_to(workspace)
            place = f"file={_escape_property(path.as_posix())}"
            if info.line is not None:
                place += f",line={info.line}"
            message = f"{bomb.test} {_headline(bomb)}\n{main_error(bomb.error)}"
            terminal.write_line(f"::error {place},title=Time bomb::{_escape(message)}")
        if self.outcome.problem:
            message = f"The check for time bombs didn't finish: {self.outcome.problem}"
            terminal.write_line(f"::error title=pytest-timebomb::{_escape(message)}")

    def write_json(self, path: Path) -> None:
        outcome = self.outcome
        data: dict[str, Any] = {
            "format": JSON_FORMAT,
            "checked_at": _iso(self.now),
            "finished": outcome.problem is None,
            "problem": outcome.problem,
            "tests_checked": len(self.tests),
            "reruns": self.reruns,
            "seconds": round(self.seconds, 1),
            "dates_tried": [
                {"name": moment.label, "at": _iso(moment.when)} for moment in outcome.tried
            ],
            "dates_gone_by": self.past_dates,
            "time_bombs": [self._describe(bomb) for bomb in self.time_bombs],
            "accepted": [
                {**self._describe(bomb), "reason": self.tests[bomb.test].accepted}
                for bomb in self.accepted
            ],
            "unconfirmed": [
                {"test": test, "why": why} for test, why in outcome.unconfirmed.items()
            ],
            "not_checked": [
                {"test": test, "on": [when.date().isoformat() for when in dates]}
                for test, dates in outcome.not_checked.items()
            ],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def _describe(self, bomb: TimeBomb) -> dict[str, Any]:
        info = self.tests[bomb.test]
        return {
            "test": bomb.test,
            "file": info.file,
            "line": info.line,
            "first_fails_on": bomb.fails_at.date().isoformat(),
            "seen_failing_at": _iso(bomb.fails_at),
            "found_by": bomb.found_by.label,
            "error": main_error(bomb.error),
        }


def _headline(bomb: TimeBomb) -> str:
    return f"passes now, first fails on {bomb.fails_at.date().isoformat()}"


def main_error(text: str) -> str:
    """Pick the most useful line from pytest's description of a failure."""
    lines = [line for line in text.splitlines() if line.strip()]
    for line in lines:
        if line.startswith("E "):
            return line[1:].strip()
    return lines[-1].strip() if lines else "no error text"


def _minute(when: datetime) -> str:
    return f"{when:%Y-%m-%d %H:%M}"


def _iso(when: datetime) -> str:
    """Include the offset from UTC, so that the time is clear on another computer."""
    return when.astimezone().isoformat(timespec="seconds")


def _join_dates(dates: Sequence[datetime]) -> str:
    return ", ".join(dict.fromkeys(when.date().isoformat() for when in dates))


def _escape(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_property(text: str) -> str:
    return _escape(text).replace(":", "%3A").replace(",", "%2C")
