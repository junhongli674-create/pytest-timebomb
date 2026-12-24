"""Move this process's clock, as asked by an environment variable.

An environment variable is used because pytest-xdist workers inherit it. Each worker
then moves its own clock while pytest is loading plugins, before it imports any tests.
"""

import os

import time_machine

ENV_VAR = "PYTEST_TIMEBOMB_CLOCK"

_traveller: time_machine.travel | None = None


def start_from_env() -> None:
    """Move the clock if the environment asks for it. Safe to call more than once."""
    global _traveller
    target = os.environ.get(ENV_VAR)
    if not target or _traveller is not None:
        return
    # A plain timestamp leaves the time zone alone, and the clock keeps ticking.
    _traveller = time_machine.travel(float(target), tick=True)
    _traveller.start()
