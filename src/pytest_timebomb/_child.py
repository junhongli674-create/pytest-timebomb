"""Run pytest with the clock moved. Started by ``_runner`` as a separate process.

The clock has to move before pytest, any plugin, any conftest or any test module is
imported, so this file moves it first and imports pytest afterwards.
"""

import json
import sys
from pathlib import Path


def main(job_path: str) -> int:
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    # Look for modules in the same places as the run that started us. This matters
    # because `pytest` and `python -m pytest` don't search the same places.
    sys.path[:] = job["sys_path"]

    import time_machine

    import pytest_timebomb
    from pytest_timebomb import _clock

    _clock.start_from_env()

    # pytest warns about plugins that were imported before it, because it can't rewrite their
    # assertions. That stops the run in projects that turn warnings into errors. This word in
    # a module's description tells pytest not to try.
    for module in pytest_timebomb, time_machine:
        module.__doc__ = f"{module.__doc__}\n\nPYTEST_DONT_REWRITE"

    import pytest

    from pytest_timebomb import _recorder

    recorder = _recorder.Recorder(Path(job["results"]), job["selection"])
    return int(pytest.main(job["args"], plugins=[recorder]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
