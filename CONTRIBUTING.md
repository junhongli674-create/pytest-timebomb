# Contributing

Thank you for helping. Small changes are welcome, and so are bug reports without a fix.

Issues labelled
[good first issue](https://github.com/opensourcedragon/pytest-timebomb/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
are small jobs that don't need you to know the code already. Leave a comment to say that you're working on one. For
anything big, open an issue first, so that you don't spend time on something that won't fit.

## Set up

You need Git and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv downloads Python if you don't have a
suitable version.

```console
git clone https://github.com/opensourcedragon/pytest-timebomb
cd pytest-timebomb
uv sync
uv run pytest -n auto --ignore tests/test_sample.py
```

To send a change, fork the repository on GitHub first, and clone your fork instead.

## Check your change

```console
uv run ruff format .
uv run ruff check .
uv run mypy
uv run pytest -n auto --ignore tests/test_sample.py
```

`tests/test_sample.py` runs the plugin on a sample suite of planted time bombs. It takes a few minutes, so you can
leave it to CI, unless you change how time bombs are found:

```console
uv run pytest tests/test_sample.py
```

## Where things are

| File | What it does |
| --- | --- |
| `src/pytest_timebomb/plugin.py` | Options, settings, the marker and pytest's hooks |
| `src/pytest_timebomb/_dates.py` | Turns `1y` or `leap-day` into a moment to try |
| `src/pytest_timebomb/_search.py` | Decides which dates to run, finds the first failing day, and confirms it |
| `src/pytest_timebomb/_runner.py` | Starts pytest again, with the clock moved |
| `src/pytest_timebomb/_child.py` | The first thing to run in that new process |
| `src/pytest_timebomb/_clock.py` | Moves the clock |
| `src/pytest_timebomb/_files.py` | Moves the dates on new files |
| `src/pytest_timebomb/_recorder.py` | Picks the tests to rerun, and notes how each one went |
| `src/pytest_timebomb/_report.py` | The terminal output, JSON file and GitHub annotations |
| `tests/test_dates.py`, `tests/test_search.py` | Quick tests of the parts that don't need pytest to run |
| `tests/test_plugin.py` | Runs the plugin on small projects, as a user would |
| `tests/test_readme.py` | Runs the examples in the README |
| `tests/sample/` | The sample suite. [Its README](tests/sample/README.md) says how to add a case |

## What a pull request needs

- A test that fails without your change.
- A change to the README if users will notice a difference, and a line in `CHANGELOG.md` under "Unreleased".
- No dates that will go by. CI runs this plugin on its own tests, so it will tell you.

A false alarm is worse than a missed time bomb, because people stop trusting the results. If you have to choose, choose
to miss one.
