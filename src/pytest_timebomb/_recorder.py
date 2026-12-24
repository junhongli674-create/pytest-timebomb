"""What happens inside a rerun: pick the right tests, and write down how they did."""

from __future__ import annotations

import itertools
import json
import os
from collections import defaultdict
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any, TypedDict

import pytest

WORKER_KEY = "timebomb_selection"


class Selection(TypedDict):
    """Which tests to run. Plain data, because it's sent to pytest-xdist workers."""

    tests: list[str]
    """The IDs of the tests to run, as they were in the normal run."""
    families: dict[str, list[str]]
    """For each parametrized function among them, the IDs of all its cases, as first found."""


SELECTION = pytest.StashKey[Selection]()
"""Only set in a rerun."""

ORIGINAL_ID = pytest.StashKey[str]()
"""Only set on a test whose ID isn't the same as in the normal run."""


POSITION = pytest.StashKey[int]()
"""When pytest found the test. Plugins such as pytest-randomly change the order afterwards."""

_positions = itertools.count()


def note_position(item: pytest.Item) -> None:
    item.stash[POSITION] = next(_positions)


def position(item: pytest.Item) -> int:
    return item.stash.get(POSITION, 0)


def family(nodeid: str) -> str | None:
    """Return the ID without its parameters, or None if it has none."""
    bracket = nodeid.find("[", nodeid.find("::") + 1)
    return nodeid[:bracket] if bracket > 0 else None


def make_selection(tests: Sequence[str], collected: Iterable[str]) -> Selection:
    """Choose ``tests`` from all the ``collected`` IDs."""
    wanted = {name for test in tests if (name := family(test))}
    families: dict[str, list[str]] = defaultdict(list)
    for nodeid in collected:
        name = family(nodeid)
        if name in wanted and name is not None:
            families[name].append(nodeid)
    return {"tests": list(tests), "families": dict(families)}


def prepare(config: pytest.Config, selection: Selection) -> None:
    """Set up a rerun, in its main process or in a pytest-xdist worker."""
    config.stash[SELECTION] = selection
    # Every chosen test has to run, and only once, whatever the normal run asked for.
    option = config.option
    option.maxfail = 0
    option.continue_on_collection_errors = True
    option.stepwise = option.stepwise_skip = option.stepwise_reset = False
    # Nobody is there to use a debugger.
    option.usepdb = option.trace = False
    # Don't replace the report and the log of the normal run, or upload anything.
    option.xmlpath = option.pastebin = None
    option.log_file = os.devnull


def is_skipped_subtest(report: pytest.TestReport) -> bool:
    """Say whether this is only a part of a test. The rest of the test still counts."""
    return report.skipped and hasattr(report, "context")


def is_not_needed(config: pytest.Config, path: Path) -> bool:
    """Say whether a file has none of the chosen tests, which saves importing it."""
    selection = config.stash.get(SELECTION, None)
    if selection is None or not path.is_file():
        return False
    files = {test.split("::")[0] for test in selection["tests"]}
    try:
        relative = path.relative_to(config.rootpath).as_posix()
    except ValueError:
        return False
    # If test IDs don't lead to files here, we can't tell what is needed.
    return relative not in files and all((config.rootpath / file).is_file() for file in files)


def select_items(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Keep only the chosen tests."""
    selection = config.stash.get(SELECTION, None)
    if selection is None:
        return
    _match_changed_ids(items, selection["families"])
    wanted = set(selection["tests"])
    dropped = [item for item in items if original_id(item) not in wanted]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = [item for item in items if original_id(item) in wanted]


def original_id(item: pytest.Item) -> str:
    """Return the ID that this test had in the normal run."""
    return item.stash.get(ORIGINAL_ID, item.nodeid)


def _match_changed_ids(items: list[pytest.Item], families: dict[str, list[str]]) -> None:
    """Work out which parametrized test is which when their IDs have changed.

    ``parametrize("day", [str(date.today())])`` puts the date in the ID, so the ID changes
    with the clock. If there are as many cases as before, they are matched by position.
    """
    cases: dict[str, list[pytest.Item]] = defaultdict(list)
    for item in items:
        if name := family(item.nodeid):
            cases[name].append(item)
    for name, old_ids in families.items():
        same_function = sorted(cases[name], key=position)
        if len(same_function) == len(old_ids) and {i.nodeid for i in same_function} != set(old_ids):
            for item, old_id in zip(same_function, old_ids, strict=True):
                item.stash[ORIGINAL_ID] = old_id


class Recorder:
    """Writes what happened to a file, as JSON lines."""

    def __init__(self, results: Path, selection: Selection) -> None:
        self.results = results
        self.selection = selection

    def _write(self, **entry: Any) -> None:
        with self.results.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")

    @pytest.hookimpl(tryfirst=True)
    def pytest_configure(self, config: pytest.Config) -> None:
        prepare(config, self.selection)

    @pytest.hookimpl(optionalhook=True)
    def pytest_configure_node(self, node: Any) -> None:
        """pytest-xdist: tell each worker which tests to run."""
        node.workerinput[WORKER_KEY] = self.selection

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self._write(kind="collect", id=report.nodeid, error=report.longreprtext)

    def pytest_runtest_logstart(self, nodeid: str) -> None:
        self._write(kind="start", id=nodeid)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if is_skipped_subtest(report):
            return
        self._write(
            kind="test",
            id=getattr(report, "timebomb_id", report.nodeid),
            phase=report.when,
            outcome=report.outcome,
            error=report.longreprtext if report.failed else "",
        )

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, exitstatus: int) -> None:
        self._write(kind="end", exitstatus=int(exitstatus))
