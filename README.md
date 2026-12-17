# Suitemod PHP Quality

[![CI](https://github.com/opensuitemod/suitemod-php-quality/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/opensuitemod/suitemod-php-quality/actions/workflows/verify.yml)
[![Latest release](https://img.shields.io/github/v/release/opensuitemod/suitemod-php-quality)](https://github.com/opensuitemod/suitemod-php-quality/releases/latest)
[![License](https://img.shields.io/github/license/opensuitemod/suitemod-php-quality)](LICENSE)

Review PHP code and test quality from a terminal or GitHub Actions.
Combine test timings, coverage, mutation results and static analysis in
one review. The CLI reads existing reports without booting your application.

[Try the CLI](#try-it) · [GitHub Actions](#github-actions) · [Documentation](docs/index.md)

## Capabilities

| Task | What you can check |
| --- | --- |
| [Static analysis](docs/review.md#review-static-analysis-beside-test-evidence) | Read PHPStan and SonarQube JSON alongside test results. Retain diagnostic IDs and messages. |
| [Coverage](docs/index.md#coverage) | Rank files by missed Clover statements and locate missed lines. |
| [Branches and paths](docs/review.md#find-decisions-that-need-a-closer-look) | Find untested decisions in PHPUnit XML and compare lines reached by passing tests. |
| [Mutation testing](docs/review.md#check-assertion-strength-with-infection) | Review surviving and uncovered Infection mutations. Compare isolated test runs locally. |
| [Test timing](docs/review.md#find-slow-tests) | Set a threshold for slow cases in JUnit and count skipped and failed cases. |
| [Test design](docs/review.md#compare-test-syntax) | Check for trivial assertions, repeated setup, similar tests, reflection and heavy use of doubles with the optional local PHP parser. |
| [Discovery](docs/index.md#test-discovery) | Find skipped files, duplicate selections and empty PHPUnit suites. Validate portable JSON case packs. |
| [Local SonarQube](docs/analysis.md) | Run the separate Docker service and scanner. Check the PHP quality profile for drift. |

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

Review test timings and a PHPStan finding together. Supply reports from
the same revision.

```sh
python3 -I quality review --junit build/junit.xml --phpstan build/phpstan.json --slow 1
```

For example, if a refund test takes 1.8 seconds and PHPStan flags an
undefined variable, both appear in the review. Raising the threshold to
`--slow 2` leaves the PHPStan finding visible.

To compare the lines reached by passing tests and locate missed decisions,
supply a PHPUnit coverage XML directory.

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

A valid review exits successfully even when it reports findings. Keep your
test runner and analyzer checks in CI. Use `--json` for all findings.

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
