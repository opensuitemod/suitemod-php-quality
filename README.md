# Suitemod PHP Quality

Check PHPUnit file discovery without starting PHP, then optionally review PHP
bugs and maintainability issues on a local SonarQube Community Build server.
The two checks run independently. Neither needs a Suitemod application or
runtime image.

## Check a project

Use Python 3.10 or newer and Git. Clone this repository beside your PHP
project and pass one or more checkout roots to the checker.

```sh
git clone https://github.com/opensuitemod/suitemod-php-quality.git
cd suitemod-php-quality
python3 check-test-layout.py ../my-php-project
```

The command exits with status 1 for findings. It looks for `phpunit.xml` and
`phpunit.xml.dist`, resolves directory and file selectors and applies each
suite's exclusions. It flags empty suites, repeated selections and unselected
`*Test.php` files under each configuration's `tests/` directory. Git supplies
tracked and unignored files. Run this on trusted checkouts with conventional
PHPUnit layouts. Custom discovery, version-specific selectors and deliberately
overlapping suites may need review. Run PHPUnit itself to confirm execution.

JSON files under a directory named `Specifications` are treated as portable
case packs. Each needs a discovered test adapter and unique case IDs.

```json
{
  "specification_version": 1,
  "rule": "invoice.total",
  "adapter": "tests/TotalTest.php",
  "cases": [
    {"id": "empty", "input": {"items": []}, "expected": {"total": "0.00"}}
  ]
}
```

This checks structure and file selection. It cannot measure line coverage,
detect equivalent assertions or prove that a business flow is covered.

## Optional local PHP analysis

On Linux with Docker Engine and Compose, start the pinned server and wait
for [the dashboard](http://127.0.0.1:9000). The embedded database is for
local evaluation. The server binds to loopback and retains data in volumes.

```sh
docker compose up -d
docker compose logs -f sonar
```

Change the initial administrator password immediately. Create a local
project such as `my-project`. In the PHP checkout, create
`sonar-project.properties` with the actual source and test paths.

```properties
sonar.projectKey=my-project
sonar.sources=src
sonar.tests=tests
sonar.inclusions=**/*.php
sonar.test.inclusions=tests/**/*.php
```

The optional policy inherits Sonar way comprehensive. It keeps bug and
vulnerability checks, delegates formatting to Pint and unused private
members to PHPStan, and flags repeated literals at five occurrences.
Review [the exclusions](policy.py) before adopting this division of work.
The profile `Suitemod PHP` is shared by all projects that
select it. Changes affect those projects. The server default stays unchanged.

Supply an administration token through `SONAR_ADMIN_TOKEN` only for setup
and verification. Run these commands from this repository. The second
command checks for drift without writing.

```sh
python3 policy.py my-project --apply
python3 policy.py my-project
unset SONAR_ADMIN_TOKEN
```

Create a separate project analysis token. Supply it via `SONAR_TOKEN` or
a mode 600 file at `~/.config/suitemod/quality/<checkout-name>.token`.
From the trusted PHP checkout run the scanner, adjusting its path as needed.

```sh
../suitemod-php-quality/scan
```

The scanner mounts the checkout read-only and submits source and findings
to the local server. Review the configured scope and exclude sensitive files
before scanning. Wait for server processing and check the project dashboard.
Run `docker compose stop` here to release memory while preserving results.

## Contribute

Report reproducible defects through [GitHub Issues](https://github.com/opensuitemod/suitemod-php-quality/issues).
For sensitive reports, follow the [private reporting instructions](https://github.com/opensuitemod/.github/blob/main/SECURITY.md).

Run the following from a clean checkout. CI runs the same checks on Linux
without credentials or application dependencies.

```sh
python3 -B -m unittest discover
docker compose config --quiet
shellcheck scan
```

Use `python3 updates.py` with Docker Buildx and registry access to compare
the pinned server and scanner digests with upstream. Review new rules and
run an isolated scan before changing pins. The command only reports changes.

[MIT license](LICENSE) applies to the scripts in this repository. The
separately downloaded server and scanner retain their own licenses.
