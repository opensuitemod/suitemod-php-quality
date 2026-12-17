# Use Suitemod PHP Quality

Use `review` for [test design, timings, mutations and static analysis](review.md),
`coverage` for [missed statements](#coverage) and `layout` for
[test discovery and portable case packs](#test-discovery). The repository
also includes an optional [local SonarQube setup](analysis.md).

## Install the CLI

The [GitHub release](https://github.com/opensuitemod/suitemod-php-quality/releases)
contains a Python zip application and its checksum. Download both into the
same directory. On Linux with Python 3.10 or newer, run

```sh
sha256sum -c SHA256SUMS
python3 php-quality --version
install -Dm755 php-quality "$HOME/.local/bin/php-quality"
```

If `~/.local/bin` is on your PATH, run `php-quality` from any directory.
Alternatively, use `python3 -I /path/to/suitemod-php-quality/quality` from
the source checkout. Only layout checking needs Git. The optional local
SonarQube setup requires the full repository and Docker.

## Test discovery

From a trusted PHP checkout run

```sh
php-quality layout
php-quality layout --json ../one ../two
```

The command exits with status 1 for findings. It uses `phpunit.xml` in
preference to `phpunit.xml.dist` in each directory. Exclusions apply to
directory scans within their suite. Explicit files are selected separately.
The checker flags empty suites, repeated selections and unselected
`*Test.php` files under each configuration's `tests/` directory. Git supplies
tracked and unignored files. Run this on trusted checkouts with conventional
PHPUnit layouts. Wildcards, custom discovery, PHP version filters and deliberately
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

Layout JSON is an array of results with `root`, `tests` (selected file count),
`packs` and `errors`. Findings and unreadable projects exit 1. Confirm actual
test execution with PHPUnit. The check cannot detect equivalent assertions.

## Coverage

Use the Clover artifact from the same checkout revision and dependencies.
If there is no report, include `--coverage-clover coverage/clover.xml` in the
project's normal PHPUnit run with PCOV or Xdebug coverage enabled.

```sh
php-quality coverage coverage/clover.xml
php-quality coverage --json coverage/clover.xml
```

A run that misses three statements might produce this output.

```text
5/8 statements covered (62.50%), 3 missed
     2 missed  src/Invoice.php  34-35
     1 missed  src/Tax.php  18
```

The report uses PHPUnit's statement totals and truncates the percentage to
two decimal places. JSON provides `covered`, `total`, `missed` and `gaps`.
Each gap contains `file`, `missed`, `lines` and `unlocated`. A method entry
can replace a statement entry in Clover. Missing locations count toward the
total without guessing which line was skipped. Paths inside the current
directory are shown relative to it. Other paths stay as recorded.

A valid report exits 0 even with gaps. Invalid arguments or an unreadable,
empty or inconsistent report exit 2. Files excluded by the PHPUnit source
filter are invisible. Check the filter and review missed outcomes before
changing tests. For example, an uncovered denial might need only a second
request after revoking access in an existing workflow.

For test timing, similar tests, decision gaps and mutation survivors see
[Review a PHP test suite](review.md).

For maintainability and bug analysis see [Run SonarQube locally](analysis.md).
