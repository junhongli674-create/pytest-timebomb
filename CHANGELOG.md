# Changelog

Changes that users will notice. Version numbers follow [semantic versioning](https://semver.org). Before 1.0, a new
minor version may change options or output.

## Unreleased

The first version, which will be 0.1.0.

- `pytest --timebomb` reruns the passing tests with the clock moved to future dates, and reports each test that will
  fail, with the first day it fails.
- `--timebomb-at` and the `timebomb_dates` setting choose the dates, including the end of the month, the end of the
  year and clock changes.
- The `timebomb_ok` marker accepts a known case, with a reason.
- Results as JSON, and as annotations and a job summary in GitHub Actions.
- Group repeated errors in the terminal report, while still counting every affected test.
- Works with pytest-xdist.

Fixed for anyone who installed it from GitHub before the first release:

- Tests that leave the clock frozen or an environment variable changed no longer hide time bombs.
- Tests with a skipped subtest are checked.
- If pytest can't start a second time, the exit code is 11 and not 0.
- Reruns no longer overwrite `--log-file` or upload anything with `--pastebin`.
- The error shown is the one that failed the test, also for chained errors and exception groups.
