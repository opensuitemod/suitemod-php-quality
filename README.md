# Suitemod PHP Quality

Find test files PHPUnit skips or selects twice, then see which statements
a test run missed. Review test syntax, timings and mutation survivors.
The CLI never boots the application or runs its tests.

## Try it

Use Python 3.10 or newer and Git. From this checkout, run

```sh
python3 -I quality layout ../my-php-project
python3 -I quality coverage ../my-php-project/coverage/clover.xml
```

The first command needs no coverage report. The second works with a report
from an existing test run, even without a source checkout. Both accept
`--json`. See [CLI installation and examples](docs/index.md).

## Review tests

Start with an existing JUnit report. Add a PHPUnit coverage XML directory
to compare the lines reached by passing tests and locate missed decisions.

```sh
python3 -I quality review --junit build/junit.xml --coverage-xml build/coverage
```

The [review guide](docs/review.md) covers the optional PHP syntax parser,
Infection results, PHPStan and SonarQube. Findings are advisory.

## GitHub Actions

Add these steps to a Linux job after checkout. The first check can run
before Composer. Run the second after PHPUnit writes both reports.

```yaml
- uses: opensuitemod/suitemod-php-quality@v1.1.0
# Run the project's existing PHPUnit coverage step here.
- uses: opensuitemod/suitemod-php-quality@v1.1.0
  with:
    clover: coverage/clover.xml
    junit: build/junit.xml
```

Omit inputs for reports you do not generate. The action also accepts
`coverage-xml`, `infection`, `phpstan` and `sonar`. Without report inputs,
it checks layout. Syntax parsing is available in the local CLI only.

For a monorepo, set `path` to the package directory on each step. The action
reads local files with Git and Python. It needs no secrets or write access.
Pin actions to the reviewed commit SHA when an immutable reference is required.

## What the results mean

- [Discovery](docs/index.md#test-discovery) checks file selection and the structure of portable JSON case packs.
- [Coverage](docs/index.md#coverage) ranks files by missed statements and lists exact line ranges when available.
- [Optional SonarQube analysis](docs/analysis.md) checks PHP defects and maintainability using a local Docker service.

A covered line may have no meaningful assertion. Two tests can execute the
same line while protecting different outcomes. Review the behavior before
adding or deleting a test.

## Contribute

Report reproducible defects through [GitHub Issues](https://github.com/opensuitemod/suitemod-php-quality/issues).
For sensitive reports, follow the [private reporting instructions](https://github.com/opensuitemod/.github/blob/main/SECURITY.md).

Run these checks from the repository root. CI also exercises the action
against an independent Git checkout.

```sh
# For the optional syntax test, export QUALITY_TEST_PARSER as described below.
python3 -B -m unittest discover
python3 build-cli.py
./php-quality --version
docker compose config --quiet
shellcheck scan
```

To include the parser integration test, follow [Compare test syntax](docs/review.md#compare-test-syntax)
and export `QUALITY_TEST_PARSER="$tools/vendor/nikic/php-parser"` before running
the checks. The parser is mandatory in CI.

Use `python3 updates.py` with Docker Buildx and registry access to compare
the pinned server and scanner digests with upstream. Review new rules and
run an isolated scan before changing pins. The command only reports changes.

The [MIT license](LICENSE) applies to this project's code. The separately
downloaded SonarQube server and scanner retain their own licenses.
