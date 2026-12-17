# Run SonarQube locally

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
Review the exclusions in `policy.py` before adopting this division of work.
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
From the Quality repository run `docker compose stop` to release memory while preserving results.
