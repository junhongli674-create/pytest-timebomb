"""Start a pytest run with the clock moved, and read back what happened."""

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from pytest_timebomb import _child, _clock, _files
from pytest_timebomb._recorder import make_selection
from pytest_timebomb._search import RunError, RunResult


@dataclass
class Runner:
    """Repeats the user's pytest command at other dates."""

    args: Sequence[str | os.PathLike[str]]
    cwd: Path
    sys_path: Sequence[str]
    environ: Mapping[str, str]
    timeout: float
    """The most seconds that one rerun may take."""
    extra_args: Sequence[str] = ()
    has_cache: bool = True
    """Whether pytest's cache is on. If it's off, its setting doesn't exist."""
    workers: int = 0
    """How many pytest-xdist workers the normal run used."""
    collected: Sequence[str] = ()
    """The IDs of all the tests in the normal run, in the order that pytest found them."""
    count: int = field(default=0, init=False)
    """How many reruns there have been."""

    def run(self, when: datetime, tests: Sequence[str], *, move_files: bool = False) -> RunResult:
        """Run the ``tests`` with the clock starting at ``when`` (naive local time).

        ``move_files`` also moves the dates on files that the tests write.
        """
        self.count += 1
        # A test that hangs can leave programs behind that still use the folder.
        with tempfile.TemporaryDirectory(prefix="timebomb-", ignore_cleanup_errors=True) as name:
            folder = Path(name)
            results, output = folder / "results.jsonl", folder / "output.txt"
            job = {
                "args": self._args(folder, len(tests)),
                "sys_path": list(self.sys_path),
                "selection": make_selection(tests, self.collected),
                "results": str(results),
            }
            job_path = folder / "job.json"
            job_path.write_text(json.dumps(job), encoding="utf-8")
            timed_out = False
            with output.open("wb") as output_file:
                try:
                    exit_code = subprocess.run(
                        [sys.executable, _child.__file__, str(job_path)],
                        cwd=self.cwd,
                        env=_environment(self.environ, when, move_files),
                        stdin=subprocess.DEVNULL,
                        stdout=output_file,
                        stderr=subprocess.STDOUT,
                        timeout=self.timeout,
                    ).returncode
                except subprocess.TimeoutExpired:
                    timed_out, exit_code = True, -1
            text = output.read_text(encoding="utf-8", errors="replace")
            lines = results.read_text(encoding="utf-8").splitlines() if results.exists() else []
        entries = []
        for line in lines:
            try:
                entries.append(json.loads(line))
            except ValueError:  # The last line may be cut short if the run was stopped.
                break
        if timed_out:
            raise RunError(
                f"the rerun at {when:%Y-%m-%d %H:%M} was stopped because it took longer than "
                f"{self.timeout:g} seconds{_last_started(entries)}. If it only needs more time, "
                "raise the timebomb_timeout setting."
            )
        return read_results(entries, tests, exit_code, text, when)

    def _args(self, folder: Path, test_count: int) -> list[str]:
        """Return the user's arguments, plus ours to leave their files alone."""
        ours = [
            *self.extra_args,
            # Keep out of pytest's temporary folders, because it only keeps the last three.
            f"--basetemp={folder / 'tmp'}",
        ]
        if self.has_cache:
            # Leave the cache alone too, so that --last-failed still works afterwards.
            ours += ["-o", f"cache_dir={folder / 'cache'}"]
        if self.workers > test_count:
            # The others would have nothing to do, and starting them takes time.
            ours.append(f"-n{test_count}")
        args = [os.fspath(arg) for arg in self.args]
        # Anything after "--" is a file name.
        end = args.index("--") if "--" in args else len(args)
        return [*args[:end], *ours, *args[end:]]


def _environment(environ: Mapping[str, str], when: datetime, move_files: bool) -> dict[str, str]:
    # Stop coverage.py from measuring the reruns, which would mix them into the user's results.
    skip = ("COVERAGE_PROCESS_", "COV_CORE_")
    environment = {key: value for key, value in environ.items() if not key.startswith(skip)}
    environment[_clock.ENV_VAR] = repr(when.timestamp())
    environment[_files.ENV_VAR] = "1" if move_files else ""
    return environment


def _last_started(entries: Sequence[Mapping[str, Any]]) -> str:
    started = [entry["id"] for entry in entries if entry["kind"] == "start"]
    return f" (the last test to start was {started[-1]})" if started else ""


def read_results(
    entries: Sequence[Mapping[str, Any]],
    tests: Sequence[str],
    exit_code: int,
    output: str,
    when: datetime,
) -> RunResult:
    """Turn the recorder's entries into one result per test."""
    tail = "\n".join(output.splitlines()[-20:])
    finished = bool(entries) and entries[-1]["kind"] == "end"
    if not finished and exit_code == pytest.ExitCode.USAGE_ERROR:
        # The same command worked before, so this is most likely a conftest.py that can't be
        # imported on this date. No test can run, so they all fail.
        return RunResult(failed=dict.fromkeys(tests, tail), start_error=tail)
    broken = (pytest.ExitCode.INTERRUPTED, pytest.ExitCode.INTERNAL_ERROR)
    if not finished or entries[-1]["exitstatus"] in broken:
        raise RunError(
            f"pytest stopped before the end of the rerun at {when:%Y-%m-%d %H:%M}"
            f"{_last_started(entries)}. Its last output was:\n{tail}"
        )

    result = RunResult()
    for entry in entries:
        if entry["kind"] == "collect":
            # The file can't even be imported on this date, so all its tests fail.
            # A folder's ID ends in its name, and the top folder's ID is empty or a dot.
            folder_or_file = entry["id"]
            for test in tests:
                if folder_or_file in ("", ".", test) or test.startswith(
                    (f"{folder_or_file}::", f"{folder_or_file}/")
                ):
                    result.failed[test] = entry["error"]
        elif entry["kind"] == "test":
            if entry["outcome"] == "failed":
                result.failed.setdefault(entry["id"], entry["error"])
            elif entry["outcome"] != "passed":
                result.skipped.add(entry["id"])
            elif entry["phase"] == "call":
                result.passed.add(entry["id"])
    result.skipped -= result.failed.keys()
    result.passed -= result.failed.keys() | result.skipped
    return result
