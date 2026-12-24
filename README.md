# pytest-timebomb

A pytest plugin that finds tests which pass today but will fail on a future date.

A test with a hard-coded date can break months later, when nobody has changed the code:

```python
def test_token_is_valid():
    token = Token(expires=date(2027, 6, 1))
    assert not token.has_expired()  # fails from 1 June 2027
```

**This project is in early development.** It isn't on PyPI yet, and its options and output will change.

## Try it

You need Python 3.11 or newer and pytest 8 or newer.

```console
pip install git+https://github.com/opensourcedragon/pytest-timebomb
pytest --timebomb
```

This runs your tests as normal. It then reruns the ones that passed with the clock moved to tomorrow, one month from
now, one year from now and the next 29 February. The clock moves before your test files are imported, so dates worked
out at import time are covered too.

For each test that fails later, it searches for the first day it fails. It then reruns the test twice on that day and
twice today, and only reports it if the results agree every time:

```text
test_token.py::test_token_is_valid passes now, first fails on 2027-06-01
    clock at 2027-06-01 09:30: assert not True
```

It works with pytest-xdist, so `pytest --timebomb -n auto` runs the reruns in parallel too.

Expect the check to add about four times your normal test time, one run for each of the four dates. In five public
projects it added between 1.3 and 4.6 times. Each time bomb adds some short runs of just the failing tests. The
[stress test results](docs/stress-test.md) have the details.

## Choosing dates

Use `--timebomb-at` once for each date. It replaces the default dates.

| Date | Meaning |
| --- | --- |
| `tomorrow`, `10d`, `2w`, `6m`, `1y` | That far from now |
| `leap-day` | The next 29 February |
| `year-end` | The last minute of the year |
| `dst:Europe/London` | 30 minutes before and after each of the next two clock changes in that time zone |
| `2030-01-31`, `2030-01-31T18:00` | A fixed date, which is skipped once it has gone by |
| `defaults` | The four default dates |

`dst:` moves the clock but doesn't change the computer's own time zone. To test in that zone too, set the `TZ`
environment variable on Linux or macOS.

## Accepting a known case

```python
@pytest.mark.timebomb_ok(reason="We renew this certificate every May")
def test_certificate(): ...
```

The test is still checked and listed, but doesn't make the run fail. A marker without a reason is ignored.

## Settings

```toml
[tool.pytest.ini_options]
timebomb_dates = ["defaults", "year-end"]
timebomb_json = "reports/timebomb.json"
timebomb_timeout = "600"
```

- `timebomb_dates`: the dates to try, written as for `--timebomb-at`.
- `timebomb_json`: a file to write the results to as JSON. `--timebomb-json PATH` does the same.
- `timebomb_timeout`: the most seconds that one rerun may take. The default is 300, or ten times as long as your
  normal run if that's longer.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Your tests pass, and no time bombs were found |
| 10 | Your tests pass, but there is at least one time bomb |
| 11 | Your tests pass, but the check for time bombs didn't finish |

If your tests already fail, you get pytest's usual exit code. In GitHub Actions, each time bomb is also shown as an
error next to the test.

## Limitations

- The clock only moves inside Python. Databases, other servers and other programs still use the real time. A test that
  compares one of those with Python's clock can be reported by mistake.
- Files that a test writes also get the real date. A test that fails only because of that isn't reported, unless it
  reads the date with `os.scandir()` or something else that doesn't go through `os.stat()`.
- Only failures on the dates it tries are found. A test that fails only on Sundays can be missed.
- The search for the first day assumes that a test keeps failing once it starts. If it fails on and off, the date shown
  is a day on which it fails, but maybe not the first.
- If a test crashes Python or hangs on a later date, the check stops there and says which test was running.
- Tests that pytest can't find on a later date, because their parameters depend on today's date, are listed as not
  checked. If the number of parameters stays the same, they are matched by position.

## License

MIT
