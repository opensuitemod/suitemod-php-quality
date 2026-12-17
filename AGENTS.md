# Suitemod PHP Quality

Use the [contributor checks](README.md#contribute). Keep PHPUnit discovery
usable with Git and the Python standard library. Use fixture directories
for layout changes. Compare Clover results with PHPUnit's statement totals.
Test all CLI commands from a standalone build outside this checkout.
Set `QUALITY_TEST_PARSER` to a trusted external PHP-Parser installation.
Check discovery, coverage and review against separate reports. Confirm a
matching line set with distinct outcomes stays advisory. Keep the
GitHub Action read-only and never execute PHP from the inspected project.
For a CLI release, build from the approved commit, check the version and
attach `php-quality` and `SHA256SUMS` to its GitHub release.
Check policy changes against an isolated local server
with a synthetic project. Preserve read-only checks and stop before applying
exclusions when the analyzer changes a rule's classification.

Keep credentials, project sources and scanner reports out of Git. Use
explicit approval for publication and remote changes.
