# Releasing

Publishing a release on GitHub starts `.github/workflows/release.yml`, which builds the package and uploads it to PyPI.
It uses [trusted publishing](https://docs.pypi.org/trusted-publishers/), so there is no password or token to store.

## Once, before the first release

1. Create an account at <https://pypi.org/account/register/> and turn on two-factor authentication.
2. Check that <https://pypi.org/project/pytest-timebomb/> says the page isn't found. If there is a project there, the
   name has been taken, and this one needs a new name.
3. At <https://pypi.org/manage/account/publishing/>, add a pending publisher for GitHub:
   - PyPI project name: `pytest-timebomb`
   - Owner: `opensourcedragon`
   - Repository name: `pytest-timebomb`
   - Workflow name: `release.yml`
   - Environment name: `pypi`

   This doesn't reserve the name, so make the first release soon afterwards.
4. In the README, replace both `pip install git+https://github.com/opensourcedragon/pytest-timebomb` commands with
   `pip install pytest-timebomb`, and remove the sentence that says it isn't on PyPI. Do this just before the release,
   because PyPI shows the README from the released version.

## Every release

1. Choose the version number. The first is `0.1.0`, which `pyproject.toml` already says. After that, change `version`
   there.
2. In `CHANGELOG.md`, rename "Unreleased" to the version and today's date, such as `## 0.1.0 (2027-01-04)`. For the
   first release, also remove the line that says "which will be 0.1.0".
3. Commit, push to `main`, and wait for the CI workflow to pass. Look at the macOS workflow too.
4. On GitHub, go to **Releases > Draft a new release**. Under **Choose a tag**, type `v` and the version, such as
   `v0.1.0`, and create it on `main`. Paste in the changelog entry and click **Publish release**.
5. Watch the **Release** workflow under **Actions**. It stops before uploading if the tag and the version in
   `pyproject.toml` don't match.
6. Try it as a new user would:

   ```console
   uvx --with pytest-timebomb pytest --help
   ```

   The options under "finding tests that will fail on a future date" should be there.

If the upload fails with `invalid-publisher`, one of the details in step 3 of the first list doesn't match. Correct it
on PyPI and rerun the failed job. A version number can't be used twice on PyPI, even after deleting it. If a release is
broken, fix it and release the next number.
