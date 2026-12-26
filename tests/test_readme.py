"""Run what the README tells people to do, so that it stays true."""

import json
import os
import re
import subprocess
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from pytest_timebomb import _clock, _dates
from pytest_timebomb.plugin import EXIT_TIME_BOMBS

README = Path(__file__).parents[1].joinpath("README.md").read_text(encoding="utf-8")
WRITTEN_ON = datetime(2026, 12, 24, 9, 30, tzinfo=UTC)


def block(language: str, containing: str) -> str:
    """Return the one code block in this language with this text in it."""
    blocks = re.findall(rf"^```{language}\n(.*?)^```$", README, re.DOTALL | re.MULTILINE)
    [found] = [text for text in blocks if containing in text]
    return str(found)


def run_on_that_day(folder: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.pop("GITHUB_ACTIONS", None)
    env.pop("GITHUB_STEP_SUMMARY", None)
    env |= {_clock.ENV_VAR: repr(WRITTEN_ON.timestamp()), "TZ": "UTC"}
    return subprocess.run(
        [sys.executable, "-m", "pytest", *args],
        cwd=folder,
        env=env,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def without_details(text: str) -> str:
    """Leave out what differs between computers: times, and the width of headings."""
    return re.sub(r"={5,}", "=====", re.sub(r"\d+\.\d+s", "?s", text))


def test_example_and_settings(tmp_path: Path) -> None:
    tmp_path.joinpath("test_voucher.py").write_text(
        block("python", "def is_valid"), encoding="utf-8"
    )
    tmp_path.joinpath("pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    done = run_on_that_day(tmp_path, "--timebomb", "--timebomb-json=out.json")
    assert done.returncode == EXIT_TIME_BOMBS, done.stdout + done.stderr
    assert without_details(block("text", "time bombs")) in without_details(done.stdout)

    data = json.loads(tmp_path.joinpath("out.json").read_text(encoding="utf-8"))
    assert data["time_bombs"] == [json.loads(block("json", "first_fails_on"))]


def test_suggested_fix(tmp_path: Path) -> None:
    broken = block("python", "def is_valid")
    fix = block("python", "timedelta(days=30)")
    fixed = fix + broken.split("date(2027, 12, 31)}\n")[1]
    tmp_path.joinpath("test_voucher.py").write_text(fixed, encoding="utf-8")
    # The settings too: this is the only place where all three are used as written.
    tmp_path.joinpath("pyproject.toml").write_text(block("toml", "timebomb_"), encoding="utf-8")
    done = run_on_that_day(tmp_path, "--timebomb")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "None found" in done.stdout
    assert "2026-12-31" in done.stdout  # year-end, from the settings
    assert tmp_path.joinpath("reports", "timebomb.json").exists()


def test_freezing_the_clock(tmp_path: Path) -> None:
    broken = block("python", "def is_valid")
    helper = broken.split("def test_voucher_is_accepted")[0]
    imports, frozen = block("python", "time_machine.travel").split("\n\n\n", 1)
    tmp_path.joinpath("test_voucher.py").write_text(
        f"{imports}\n{helper}{frozen}", encoding="utf-8"
    )
    tmp_path.joinpath("pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    done = run_on_that_day(tmp_path, "--timebomb")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "1 passed" in done.stdout
    assert "None found" in done.stdout


def test_every_date_in_the_table_works() -> None:
    table = README.split("| Date | Meaning |")[1].split("\n\n")[0]
    specs = [
        spec
        for row in table.splitlines()
        if row.startswith("| `")
        for spec in re.findall(r"`([^`]+)`", row.split("|")[1])
    ]
    assert len(specs) >= 10
    for spec in specs:
        moments, past = _dates.resolve([spec], WRITTEN_ON.replace(tzinfo=None))
        assert moments, spec
        assert not past, spec
    assert set(tomllib.loads(block("toml", "timebomb_"))["tool"]["pytest"]["ini_options"]) == {
        "timebomb_dates",
        "timebomb_json",
        "timebomb_timeout",
    }


def test_marker_example(tmp_path: Path) -> None:
    tmp_path.joinpath("test_marker.py").write_text(block("python", "timebomb_ok"), encoding="utf-8")
    tmp_path.joinpath("pytest.ini").write_text(
        "[pytest]\naddopts = --strict-markers\n", encoding="utf-8"
    )
    done = run_on_that_day(tmp_path, "-v")
    assert done.returncode == 0, done.stdout
    assert "test_certificate PASSED" in done.stdout
