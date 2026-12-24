# pytest-timebomb

A pytest plugin that finds tests which pass today but will fail on a future date.

A test with a hard-coded date can break months later, when nobody has changed the code:

```python
def test_token_is_valid():
    token = Token(expires=date(2027, 6, 1))
    assert not token.has_expired()  # fails from 1 June 2027
```

**This project is in early development.** It isn't on PyPI yet, and its options and output will change.

## What works today

`pytest --timebomb` runs your tests as normal. It then reruns the ones that passed with the clock moved to
tomorrow, one month from now, one year from now and the next 29 February, and lists any that fail. The clock moves
before your test files are imported, so dates worked out at import time are covered too.

It exits with code 10 if it finds a time bomb, and 11 if it couldn't finish checking. If your tests already fail
today, you get pytest's usual exit code.

To try it, you need Python 3.11 or newer:

```console
pip install git+https://github.com/opensourcedragon/pytest-timebomb
pytest --timebomb
```

## Not done yet

- The date shown is the first of those four dates on which the test fails, not the exact day it starts failing.
- Results aren't confirmed with a second run, so a flaky test can be reported by mistake.
- You can't choose the dates or accept a known case.
- The clock only moves inside Python. Databases, other servers and other programs still see the real date.

## License

MIT
