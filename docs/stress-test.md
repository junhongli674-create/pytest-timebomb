# Stress test

Results from 24 December 2026, for the version in development on that day.

## A sample suite with planted time bombs

`tests/sample` is a small made-up project. It runs with the clock set to 20 January 2027, on the default dates, the
last minute of the year and the next clock changes in London. `tests/test_sample.py` checks the result in CI on
Linux, Windows and macOS, with and without pytest-xdist.

| | Planted | Result |
| --- | --- | --- |
| Time bombs | 31 | All found, each with the right date |
| Harmless tests that use dates | 30 | None reported |

The time bombs cover dates, times, UTC times and timestamps; dates worked out at import time, in another file, in a
default argument and in a class; parametrized, async, unittest and subtest cases; setup, teardown and import errors;
expiry dates in a data file and a cookie; ages, day counts, hard-coded years, December, 29 February and a clock
change; and tests that freeze time but use something worked out before that. The harmless ones include tests that
use freezegun, time-machine and mocks.

One more time bomb is reported on a later date than its first. It fails on some days and passes on others, which
is a known limitation (below).

## Five public projects

Run in GitHub Actions with Python 3.13 on Linux, by `.github/workflows/stress.yml`, at the commits listed there.

| Project | Tests checked | Reported, default dates | Reported, more dates | Normal run | Added by default dates |
| --- | --- | --- | --- | --- | --- |
| arrow | 1904 | 0 | 0 | 11.1 s | 14.5 s (1.3 times) |
| dateutil | 5063 | 0 | 0 | 18.7 s | 70.1 s (3.8 times) |
| itsdangerous | 297 | 0 | 0 | 0.8 s | 3.5 s (4.6 times) |
| PyJWT | 473 | 0 | 0 | 6.0 s | 25.1 s (4.2 times) |
| Werkzeug | 1017 | 0 | 0 | 6.9 s | 26.2 s (3.8 times) |

- "More dates" adds the last minute of the year, the next clock changes in London and New York, and 5, 12 and 30 years
  ahead: 16 dates in all.
- To make sure that a time bomb would be found in these projects, the workflow then adds one to each project's own
  tests. All five were found, with the right date.
- The tests' own uses of today's date, and any far-off dates written in them, were also read through by hand. That
  turned up nothing that should have been reported. One test has a token that expires in the year 2286, which is
  further ahead than any date tried.
- Three of dateutil's tests fail in this setup without the plugin too. They depend on the computer's time zone files.

**One test wasn't reported, but was listed as failing once**, in the first of two full runs. arrow's `test_timestamp`
compares a rounded number with one that is cut off. By our sums, they differ for about one time in four between
January 2038 and May 2041, and never today. It failed on one of the dates tried and passed when that was repeated, so
the plugin treated it as flaky, which it is on those dates.

## What went wrong, and was fixed

- **Projects that turn warnings into errors couldn't be checked at all.** Every rerun stopped at once, with exit
  code 11. This hit four of the five public projects.
- **Tests that write a file and check that it's new were reported**, because files get the real date. A failure is now
  repeated with the dates on new files moved too, and isn't reported if it then passes.
- **A time bomb could be missed if a plugin shuffles the tests** and their IDs contain today's date, because they were
  matched up in the wrong order.

Later, a second look at the finished plugin tried odd projects that the tests above don't cover. These problems were
fixed, each with a test:

- **A test that froze the clock and never unfroze it made the check useless.** The dates to try were worked out from the
  frozen clock, so they were in the past, and the plugin said that it had found nothing. A test that changed an
  environment variable and didn't change it back could also hide a time bomb.
- **A test with a skipped subtest wasn't checked**, and nothing said so.
- **If pytest couldn't start a second time, the exit code was 0**, as if all was well. It's now 11, with pytest's message.
- With `-p no:cacheprovider --strict-config`, none of the tests could be checked.
- With `--exitfirst`, tests with today's date in their IDs could be mixed up.
- pytest's `--log-file` was overwritten by the reruns, and `--pastebin` would have uploaded each of them.
- `pytest.main([Path("tests")])` with `--timebomb` crashed.
- For an error caused by another error, the message shown was the first one, but the line number was the last one's.
  Exception groups had no message at all.

## Known limitations

- A test that only fails on dates that weren't tried is missed. The sample suite has one that fails on the 13th of each
  month.
- If a test fails on and off, the date shown may not be the first. In the sample suite, one that first fails on
  29 January is reported for 31 October.
- Certificates are checked with the real time. With the clock moved to 2030, Python's `ssl` module still accepted a
  certificate that was valid for only 30 days. This was tried by hand on Linux.
- A test that compares Python's clock with another program's, or reads a new file's date with `os.scandir()`, is
  still reported by mistake. `test_known_false_alarms` shows both.

## Added time

With no time bombs, the four default dates mean four extra runs, so expect the check to add about four times your normal
test time. That's what the table above shows, apart from arrow: its normal run measures coverage, and the extra runs
don't. Python and pytest also have to start each time, which shows most in a very quick suite.

Each time bomb adds short runs of just the failing tests, to find its first date and confirm it. The sample suite is
an extreme case: finding dates for 32 tests took 223 reruns and 74 seconds with three pytest-xdist workers on a
desktop PC.

pytest-xdist helps: on the same PC, 1,000 made-up tests of 0.02 seconds each took 21 seconds plus 83 for the check,
and with `-n4` they took 5 seconds plus 23.
