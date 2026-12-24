"""Cases that the README says the plugin gets wrong. If one starts to work, update the README."""

from datetime import date


def test_missed_because_no_tried_date_is_the_13th():
    assert date.today().day != 13


def test_wrong_first_date_because_it_fails_on_and_off():
    # Fails on the 29th, 30th or 31st of some months, first on 29 January 2027.
    today = date.today()
    assert today.replace(month=today.month % 12 + 1)
