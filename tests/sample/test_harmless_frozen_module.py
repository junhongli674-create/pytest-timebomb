"""In its own file, because the clock stays frozen for every test after the first."""

from datetime import date

import pytest
from freezegun import freeze_time


@pytest.fixture(scope="module")
def frozen_module():
    with freeze_time("2026-05-05"):
        yield


def test_module_scoped_freeze(frozen_module):
    assert date.today() == date(2026, 5, 5)
