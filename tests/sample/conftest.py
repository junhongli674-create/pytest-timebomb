from datetime import date

import pytest


@pytest.fixture
def licence():
    if date.today() > date(2027, 8, 31):
        raise RuntimeError("licence expired")
    return "licence"


@pytest.fixture
def tidy_up():
    yield
    assert date.today() < date(2027, 9, 15), "the old bucket has been deleted"
