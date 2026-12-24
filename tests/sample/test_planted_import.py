"""This whole file can't be imported from 1 October 2027."""

from datetime import date

if date.today() >= date(2027, 10, 1):
    raise RuntimeError("remove this workaround")


def test_one():
    pass


def test_two():
    pass
