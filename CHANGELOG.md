# Changelog

## 1.1.0

- Review JUnit timings, PHPUnit branch and path gaps and matching line coverage.
- Compare test syntax with an optional trusted PHP-Parser installation.
- Report Infection survivors and compare isolated mutation outcomes.
- Import PHPStan and SonarQube findings, retaining their rule identifiers.
- Read analysis reports from the GitHub Action without running project code.

## 1.0.0

- Run discovery and Clover reporting as a standalone CLI or a GitHub Action.
- Report missed statements by file and line range, with JSON for automation.
- Respect local PHPUnit configuration precedence and explicit file selections.
- Check PHPUnit suite membership and portable JSON case packs.
- Provide a local SonarQube service, PHP policy and read-only scanner mount.
- Compare pinned server and scanner images with upstream releases.
