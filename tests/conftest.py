pytest_plugins = ["pytester"]

# Not our own tests: test_sample.py runs them in a separate pytest.
collect_ignore = ["sample"]
