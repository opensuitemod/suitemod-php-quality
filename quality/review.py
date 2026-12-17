"""Advisory test review. Use independent evidence instead of a synthetic quality score."""

from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import subprocess

import layout
import reports


def configure(parser):
    parser.add_argument('--junit', type=Path, help='PHPUnit JUnit XML')
    parser.add_argument('--slow', type=float, default=1, help='slow test threshold in seconds (default: 1)')
    parser.add_argument('--coverage-xml', type=Path, help='PHPUnit XML coverage directory')
    parser.add_argument('--infection', type=Path, help='full Infection JSON with all outcomes')
    parser.add_argument('--test-mutants', nargs=2, action='append', metavar=('JUNIT', 'JSON'),
                        help='compare individual Infection runs, once per test')
    parser.add_argument('--phpstan', type=Path, help='PHPStan JSON')
    parser.add_argument('--sonar', type=Path, help='complete SonarQube issues/search JSON')
    parser.add_argument('--parser', type=Path, help='trusted nikic/php-parser 5 installation outside the project')


def static_review(parser):
    parser = parser.resolve()
    root = Path.cwd()
    if parser.is_relative_to(root) or not (parser / 'lib/PhpParser/ParserFactory.php').is_file():
        raise ValueError('Supply a trusted nikic/php-parser installation outside the project')
    files = [str(path) for path in layout.owned_files(root) if path.name.endswith('Test.php')]
    if not files:
        raise ValueError('No *Test.php files found in Git checkout')
    source = __spec__.loader.get_data(str(Path(__file__).with_name('inspect.php'))).decode()
    result = subprocess.run(['php', '-d', 'register_argc_argv=1', '-d', 'auto_prepend_file=', '-d', 'auto_append_file=',
                             '-r', source.removeprefix('<?php'), '--', str(parser)],
                            input=json.dumps(files), capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or 'Unable to parse the test files')
    methods = json.loads(result.stdout)
    findings = []
    groups = defaultdict(list)
    for method in methods:
        name = method['class'] + '::' + method['method']
        for rule, line, message in method['issues']:
            findings.append(reports.finding(rule, f"{method['location'].rsplit(':', 1)[0]}:{line}", message, test=name))
        for kind in ('body', 'setup'):
            if method[kind]:
                groups[method['class'], kind, method[kind]].append(method)
    for (_, kind, _), group in groups.items():
        if kind == 'body' and len(group) > 1:
            rule, message = 'same-body', 'Matching test syntax after local variable renaming'
        elif kind == 'setup' and len({test['body'] for test in group}) >= 3:
            rule, message = 'repeated-setup', 'Three shared initial assignments across different tests'
        else:
            continue
        findings.append(reports.finding(rule, group[0]['location'], message,
                                        tests=[t['class'] + '::' + t['method'] for t in group],
                                        locations=[t['location'] for t in group]))
    return dict(files=len(files), methods=len(methods)), findings


def run(args):
    if not args.junit and args.slow != 1:
        raise ValueError('--slow requires --junit')
    evidence = {}
    findings = []
    if args.parser:
        evidence['syntax'], rows = static_review(args.parser)
        findings.extend(rows)
    if args.junit:
        if not math.isfinite(args.slow) or args.slow <= 0:
            raise ValueError('Slow threshold must be a positive number of seconds')
        evidence['junit'], rows = reports.junit(args.junit, args.slow)
        findings.extend(rows)
    if args.coverage_xml:
        evidence['coverage'], rows = reports.coverage(args.coverage_xml)
        findings.extend(rows)
    if args.infection:
        evidence['infection'], rows, _ = reports.infection(args.infection)
        findings.extend(rows)
    if args.test_mutants:
        if len(args.test_mutants) < 2:
            raise ValueError('Supply --test-mutants at least twice')
        evidence['mutation_comparison'] = {'runs': len(args.test_mutants)}
        findings.extend(reports.compare_mutations(args.test_mutants))
    for key, importer in [('phpstan', reports.phpstan), ('sonar', reports.sonar)]:
        if path := getattr(args, key):
            rows = importer(path)
            evidence[key] = dict(issues=len(rows))
            findings.extend(rows)
    if not evidence:
        raise ValueError('Supply a report or --parser. See review --help.')
    return dict(evidence=evidence, counts=dict(Counter(f['rule'] for f in findings)), findings=findings)


def display(report):
    for source, stats in report['evidence'].items():
        print(source, ', '.join(f'{k}={v}' for k, v in stats.items()))
    print(f"{len(report['findings'])} advisory findings")
    seen = Counter()
    for finding in report['findings']:
        rule = finding['rule']
        seen[rule] += 1
        if seen[rule] <= 5:
            print(f"  [{rule}] {finding['location']}  {finding['message']}")
            if 'tests' in finding:
                print('    ' + ', '.join(finding['tests'][:5]))
        elif seen[rule] == 6:
            print(f"  [{rule}] {report['counts'][rule] - 5} more. Use --json for all results.")
