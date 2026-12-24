# Sample suite

A small made-up project whose tests contain planted time bombs, and harmless tests that look like them.
`tests/test_sample.py` runs it with the clock set to 20 January 2027, so these fixed dates never go out of date, and
checks that every planted case is found on the right date and nothing else is reported.

To add a case, write a test in one of these files. If it's a time bomb, add its date to `PLANTED` in
`tests/test_sample.py`.
