"""The plugin object used inside the runs with a moved clock."""

import json
from pathlib import Path
from typing import Any

import pytest

SELECT_KEY = "timebomb_select"


def select_items(config: pytest.Config, items: list[pytest.Item], select: list[str]) -> None:
    """Keep only the tests named in ``select``."""
    wanted = set(select)
    dropped = [item for item in items if item.nodeid not in wanted]
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = [item for item in items if item.nodeid in wanted]


class Recorder:
    """Run only the chosen tests, and write what happened to a file as JSON lines."""

    def __init__(self, results: Path, select: list[str]) -> None:
        self.results = results
        self.select = select

    def _write(self, **entry: Any) -> None:
        with self.results.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")

    @pytest.hookimpl(tryfirst=True)
    def pytest_configure(self, config: pytest.Config) -> None:
        # Every chosen test has to run, whatever the original run asked for.
        config.option.maxfail = 0

    @pytest.hookimpl(optionalhook=True)
    def pytest_configure_node(self, node: Any) -> None:
        """pytest-xdist: tell each worker which tests to keep."""
        node.workerinput[SELECT_KEY] = self.select

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        select_items(config, items, self.select)

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self._write(kind="collect", id=report.nodeid, error=report.longreprtext)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        self._write(
            kind="test",
            id=report.nodeid,
            phase=report.when,
            outcome=report.outcome,
            error=report.longreprtext if report.failed else "",
        )

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, exitstatus: int) -> None:
        self._write(kind="end", exitstatus=int(exitstatus))
