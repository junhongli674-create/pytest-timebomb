"""Make the dates on new files agree with a moved clock.

The operating system stamps files with the real time. A test that writes a file and checks
that it's new fails when only Python's clock has moved, though nothing is wrong with it.
Repeating a failure with this switched on tells such a test from a real time bomb.

It isn't used for every rerun because it can't reach all the ways to read a file's date,
such as os.scandir().
"""

import os
from collections.abc import Callable
from typing import Any

import time_machine

ENV_VAR = "PYTEST_TIMEBOMB_FILE_DATES"

SLACK = 2.0
"""Seconds. Some file systems round the time."""

_started = 0.0
_ahead = 0.0
"""How far the clock was moved, in seconds. A test may move it again, but not for files."""


def follow_clock(target: float) -> None:
    """Move the dates on new files, if the environment asks for it.

    Called each time that the clock has been moved to ``target``.
    """
    global _ahead, _started
    if not os.environ.get(ENV_VAR):
        return
    real_now = time_machine.escape_hatch.time.time()
    _ahead = target - real_now
    if _started:
        return
    _started = real_now
    for name in ("stat", "lstat", "fstat"):
        original = getattr(os, name)
        moved = _move_dates(original)
        setattr(os, name, moved)
        # Libraries look in these sets to see what a function can do.
        for abilities in (os.supports_dir_fd, os.supports_fd, os.supports_follow_symlinks):
            if original in abilities:
                abilities.add(moved)


def _move_dates(original: Callable[..., os.stat_result]) -> Callable[..., os.stat_result]:
    def stat(*args: Any, **kwargs: Any) -> os.stat_result:
        return with_moved_dates(original(*args, **kwargs))

    return stat


def with_moved_dates(result: os.stat_result) -> os.stat_result:
    """Shift the dates that were set by the real clock since this process started."""
    real_now = time_machine.escape_hatch.time.time()
    reduced: Any = result.__reduce__()
    fields, extra = list(reduced[1][0]), dict(reduced[1][1])
    # The first ten fields are the whole numbers that a stat result has as a tuple.
    for position, name in ((7, "st_atime"), (8, "st_mtime"), (9, "st_ctime")):
        if _started - SLACK <= extra[name] <= real_now + SLACK:
            extra[name] += _ahead
            extra[f"{name}_ns"] += int(_ahead * 1e9)
            fields[position] = int(extra[name])
    return os.stat_result(fields, extra)
