"""Start a pytest run with the clock moved, and read back what happened."""

import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from pytest_timebomb import _child, _clock


class RunError(Exception):
    """A run with the clock moved didn't finish, so its results can't be used."""


@dataclass
class RunResult:
    """What happened to each test in one run."""

    passed: set[str] = field(default_factory=set)
    failed: dict[str, str] = field(default_factory=dict)
    """Test ID to error text."""


@dataclass
class Runner:
    """Repeats the user's pytest command at other dates."""

    args: Sequence[str]
    cwd: Path
    sys_path: Sequence[str]

    def run(self, when: datetime, select: Sequence[str]) -> RunResult:
        """Run the ``select`` tests with the clock starting at ``when`` (naive local time)."""
        with tempfile.TemporaryDirectory(prefix="pytest-timebomb-") as folder:
            results = Path(folder, "results.jsonl")
            job = {
                # Keep pytest's cache out of the way, so --last-failed still works later.
                "args": [*self.args, "-o", f"cache_dir={Path(folder, 'cache')}"],
                "sys_path": list(self.sys_path),
                "select": list(select),
                "results": str(results),
            }
            job_path = Path(folder, "job.json")
            job_path.write_text(json.dumps(job), encoding="utf-8")
            process = subprocess.run(
                [sys.executable, _child.__file__, str(job_path)],
                cwd=self.cwd,
                env={**os.environ, _clock.ENV_VAR: repr(when.timestamp())},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
            )
            lines = results.read_text(encoding="utf-8").splitlines() if results.exists() else []
        return read_results([json.loads(line) for line in lines], select, process.stdout)


def read_results(
    entries: Sequence[dict[str, str]], select: Sequence[str], output: str
) -> RunResult:
    """Turn the recorder's entries into one result per test."""
    if not entries or entries[-1]["kind"] != "end":
        tail = "\n".join(output.splitlines()[-20:])
        raise RunError(f"pytest stopped before the end of the run. Its last output was:\n{tail}")

    result = RunResult()
    for entry in entries:
        if entry["kind"] == "collect":
            # The file can't even be imported on this date, so all its tests fail.
            for nodeid in select:
                if nodeid == entry["id"] or nodeid.startswith(entry["id"] + "::"):
                    result.failed[nodeid] = entry["error"]
        elif entry["kind"] == "test":
            if entry["outcome"] == "failed":
                result.failed.setdefault(entry["id"], entry["error"])
            elif entry["phase"] == "call" and entry["outcome"] == "passed":
                result.passed.add(entry["id"])
    result.passed -= result.failed.keys()
    return result
