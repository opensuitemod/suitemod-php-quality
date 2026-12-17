# Suitemod PHP Quality

Find test files PHPUnit skips or selects twice and see
which statements a test run missed. The CLI reads Git, PHPUnit configuration
and Clover XML. It never boots the application or runs its tests.

## Try it

Use Python 3.10 or newer and Git. From this checkout, run

```sh
python3 -I quality layout ../my-php-project
python3 -I quality coverage ../my-php-project/coverage/clover.xml
```

The first command needs no coverage report. The second works with a report
from an existing test run, even without a source checkout. Both accept
`--json`. See [CLI installation and examples](docs/index.md).

## GitHub Actions

Add these steps to a Linux job after checkout. The first check can run
before Composer. Run the second only after PHPUnit writes the report.

```yaml
- uses: opensuitemod/suitemod-php-quality@v1.0.0
# Run the project's existing PHPUnit coverage step here.
- uses: opensuitemod/suitemod-php-quality@v1.0.0
  with:
    clover: coverage/clover.xml
```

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

Run these checks from the repository root. CI also exercises both action modes
against an independent Git checkout.

```sh
python3 -B -m unittest discover
python3 build-cli.py
./php-quality --version
docker compose config --quiet
shellcheck scan
```

Use `python3 updates.py` with Docker Buildx and registry access to compare
the pinned server and scanner digests with upstream. Review new rules and
run an isolated scan before changing pins. The command only reports changes.

The [MIT license](LICENSE) applies to this project's code. The separately
downloaded SonarQube server and scanner retain their own licenses.
