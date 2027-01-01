# Contributing to WeeklyDigest Community

Bugs, translations, documentation and tests are welcome. Use English, Arabic or Russian in issues. If the issue could put a reader at risk, follow the [private reporting guidance](SECURITY.md) first.

## Local setup

Use Python 3.11 or newer and Node.js 24 for the browser logic tests. From a checkout, create and activate a virtual environment using your shell's usual commands. Then run the checks below. No npm install is required.

```sh
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
node --test tests/library.test.js
python -m build
```

Dependency installation and an isolated build may download packages. The tests use fixtures and controlled transports. Keep them independent of live feeds, accounts and local browser history.

## Make a useful change

1. Reproduce the problem with the smallest possible sample. Replace publisher content and personal data with synthetic examples. Give feed timestamps an explicit time zone.
2. Keep a change focused. Include a regression test when correcting behavior. Keep the keys in `weeklydigest/static/strings.js` synchronized across languages.
3. For interface changes, start `python -m weeklydigest --offline`. Check the [manual walkthrough](docs/checks.md) on a narrow and a wide window. Note any checks you couldn't run.
4. Open a pull request describing the user-visible result. Include the commands you ran and any limitations. Use your own work or explain its license. By contributing, you agree to make your contributions available under the project's [MIT license](LICENSE).

## Where to start

- **Feed parsing** lives in `weeklydigest/feeds.py`. Cover publisher variations in `tests/test_feeds.py` using short invented documents.
- **Time and cache behavior** live in `weeklydigest/engine.py`. Pass a fixed UTC clock in tests.
- **Translations and navigation** live under `weeklydigest/static/`. Check keyboard focus, mixed-direction titles and the empty state.
- **Documentation** lives under `docs/`. Corrections to the Arabic or Russian guides are especially welcome.

## Maintainer checklist

Review the change and its tests, check the installed wheel outside the checkout, and document user-visible behavior in the changelog. For release builds, verify that the version in the package, CLI and project metadata agrees. Tag the exact tested commit. Never attach a feed cache, reading list or local configuration to a release.
