"""Move this process's clock, as asked by an environment variable.

An environment variable is used because pytest-xdist workers inherit it. Each worker
then moves its own clock while pytest is loading plugins, before it imports any tests.
"""

import os
import time
from datetime import date
from typing import Any

import time_machine

from pytest_timebomb import _files

ENV_VAR = "PYTEST_TIMEBOMB_CLOCK"

_target = 0.0
_clock: Any = None  # time-machine has renamed this class, so it isn't named here.


def start_from_env() -> None:
    """Move the clock if the environment asks for it. Safe to call more than once."""
    global _clock, _target
    target = os.environ.get(ENV_VAR)
    if not target or _clock is not None:
        return
    _target = float(target)
    # A plain timestamp leaves the time zone alone, and the clock keeps ticking.
    _clock = time_machine.travel(_target, tick=True).start()
    _files.follow_clock(_target)


def stay_on_date() -> None:
    """Go back to the chosen moment if the clock has since ticked into another day.

    Without this, a long run that starts in the last minute of the year would run most
    of its tests on 1 January.
    """
    if _clock is not None and date.fromtimestamp(time.time()) != date.fromtimestamp(_target):
        _clock.move_to(_target, tick=True)
        _files.follow_clock(_target)
