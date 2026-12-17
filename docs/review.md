# Review a PHP test suite

Start with a question about one behavior. Reuse evidence from the same
revision, dependency lock, PHP version and test selection. The CLI reads
the reports you supply. It cannot verify their provenance or identify
requirements missing from the code.

## Find slow tests

Record JUnit during a normal run without Xdebug coverage or a profiler.
Use a test database owned by the project.

```sh
mkdir -p build
vendor/bin/phpunit --log-junit build/junit.xml
php-quality review --junit build/junit.xml --slow 1
```

Time is in seconds and includes setup. The default threshold is one second.
Check for cold starts, parallel workers and fixture costs before changing
a test. The report counts skipped and failed cases separately. Keep
PHPUnit's own exit status as the CI gate.

## Find decisions that need a closer look

For line coverage alone, use [Clover](index.md#coverage). To measure branches
and paths with PHPUnit 13 and Xdebug, enable coverage on a focused run.
Path coverage can be expensive. Use `--branch-coverage` alone when sufficient.

```sh
XDEBUG_MODE=coverage vendor/bin/phpunit --path-coverage --coverage-xml build/coverage
php-quality review --coverage-xml build/coverage
```

Keep the XML directory intact. Its index references per-file reports.
The CLI checks file names and available hashes, ranks method and function
gaps by missed branches, then missed paths, and shows the declaration line.
Check the source to identify the actual decision. A missed path may be
unreachable. Zero methods with branch data means there is no evidence
about method branches.

`same-lines` groups successful tests with identical sets of at least three
executed source lines in the report. The source filter, data sets and
shared fixtures affect these groups. One test may check a denied request
and another a successful retry. Compare observable outcomes before combining
tests.

## Compare test syntax

This optional check requires PHP 8.2+ with tokenizer, Git and a trusted
[PHP-Parser](https://github.com/nikic/PHP-Parser) 5 installation. Provision
it outside the PHP checkout. Use a dedicated folder and keep its Composer
lock. In a shell at the root of the PHP project run

```sh
tools="$HOME/.local/share/suitemod-php-quality"
mkdir -p "$tools"
composer --working-dir="$tools" require --no-plugins --no-scripts nikic/php-parser:5.10.0
php-quality review --parser "$tools/vendor/nikic/php-parser"
```

The CLI loads the trusted parser directly. It reads Git-visible `*Test.php`
files without loading the application's autoloader, bootstrap or tests.
It inspects public `test*` and PHPUnit `#[Test]` methods in concrete classes,
including files outside the configured suites. Use `layout` to check suite
selection. Pest functions, inherited tests and helper methods are outside
the scope of this check.

| Finding | What to verify |
| --- | --- |
| `same-body` | Within one class the syntax trees match after renaming locals and the method. Literals, call order and attributes remain significant. Check fixtures, external state and data providers. |
| `trivial-assertion` | A literal boolean or null check, or a comparison of the same variable or literal, may never observe production behavior. |
| `repeated-setup` | Three different bodies begin with the same three assignments. Extract a fixture only when the preconditions genuinely belong together. |
| `many-doubles` | Four or more mock or stub factory calls may obscure the behavior. Check whether a smaller boundary would be clearer. |
| `reflection-access` | The test invokes a method or reads or writes a property through reflection. Check whether a public operation provides the same evidence. |

These are structural hints. Variable variables, nested scopes, aliases,
dynamic calls and double factories inside helpers can affect matches.

## Check assertion strength with Infection

Install [Infection](https://infection.github.io/) in the project separately.
Use its full JSON log with all outcomes. A summary cannot identify survivors.
For example, from a project configured for Infection 0.35 with Xdebug run

```sh
XDEBUG_MODE=coverage vendor/bin/infection --log-verbosity=all --logger-json=build/infection.json
php-quality review --infection build/infection.json
```

An escaped mutant was exercised but survived. Check for an equivalent
change before adding an assertion. An uncovered mutant never exercised the
change. Investigate errors and timeouts separately. Keep the full log
private because it may include source text and command output.

For a suspected duplicate, isolate **one passing test per run**. Use
a dedicated PHPUnit configuration or fixture for each test. Verify the
actual mutant processes ran in isolation. A filter on the initial PHPUnit
run alone can still let other tests kill the mutation. Keep the same source
paths, revision, mutators and settings. Supply each single-test JUnit file
followed by its corresponding full Infection JSON.

```sh
php-quality review \
  --test-mutants build/first.xml build/first.json \
  --test-mutants build/second.xml build/second.json
```

The comparison expects plain PHPUnit output with one named failure for
each kill or one successful test for each survivor. Missing output, custom
printers, data set names that differ between tools, or incomplete runs
can prevent comparison. It requires identical mutant IDs, mutation
descriptions and outcomes, including at least one kill. Identical results
only describe the mutations tried. A test can still protect a different
business rule.

## Review static analysis beside test evidence

Use PHPStan's JSON format and an existing complete JSON response from
SonarQube's `api/issues/search` for one project's unresolved issues. Retain
the `paging` object. A partial page is rejected. Keep credentials out of
artifacts. See [local analysis](analysis.md).

```sh
vendor/bin/phpstan analyse --error-format=json > build/phpstan.json
php-quality review --phpstan build/phpstan.json --sonar build/issues.json --json
```

Both reports are optional. The CLI preserves each tool's diagnostic IDs
and messages in JSON. The tools may report the same problem. Check the
file, line and underlying rule before counting distinct defects.

## Interpret results

Combine inputs in one `review` command. Text shows up to five examples
per rule. Use `--json` for all findings, counts and evidence. Inputs may
contain sensitive paths or messages. Use trusted local reports.

A valid review exits 0 even with findings. Unreadable or unsupported inputs
exit 2. The command never deletes tests or modifies quality gates.
