"""Read external reports without running a test, loading PHP, or contacting a server."""

import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

from clover import number


def finding(rule, location, message, **evidence):
    return dict(rule=rule, location=location, message=message, **evidence)


def junit(path, seconds):
    root = ET.parse(path).getroot()
    cases = list(root.iter('testcase'))
    if root.tag not in ('testsuites', 'testsuite') or not cases:
        raise ValueError('Expected a PHPUnit JUnit report with test cases')
    slow = []
    skipped = failed = 0
    for case in cases:
        if case.find('skipped') is not None:
            skipped += 1
            continue
        failed += int(case.find('failure') is not None or case.find('error') is not None)
        name = case.get('class') or case.get('classname')
        elapsed = float(case.get('time', 'nan'))
        if not name or not case.get('name') or elapsed < 0 or not math.isfinite(elapsed):
            raise ValueError('Each JUnit case needs a class, name and nonnegative time')
        if elapsed >= seconds:
            slow.append(finding('slow-test', name + '::' + case.get('name'),
                                f'{elapsed:.3f}s including setup', seconds=elapsed))
    slow.sort(key=lambda item: -item['seconds'])
    return dict(cases=len(cases), skipped=skipped, failures=failed), slow


def coverage(directory):
    """Read only files listed in this run's XML index. Ignore old files in the directory."""
    directory = directory.resolve()
    index_path = directory / 'index.xml'
    if index_path.is_symlink():
        raise ValueError('Coverage index must be a regular file')
    index = ET.parse(index_path).getroot()
    project = index.find('{*}project')
    if project is None:
        raise ValueError('Expected a PHPUnit coverage XML directory containing index.xml')
    passed = {test.attrib['name'] for test in project.findall('{*}tests/{*}test')
              if test.get('status') == 'success'}
    hits = defaultdict(set)
    gaps = []
    files = set()
    measured = 0
    for ref in project.iterfind('.//{*}file'):
        href = ref.attrib['href']
        path = (directory / href).resolve()
        if not path.is_relative_to(directory) or path.suffix != '.xml' or path in files:
            raise ValueError(f'Invalid or repeated coverage file: {href}')
        files.add(path)
        source = ET.parse(path).getroot().find('{*}file')
        if source is None or source.get('hash') != ref.get('hash') or source.get('name') != ref.get('name'):
            raise ValueError(f'Coverage detail does not match index: {href}')
        file = href.removesuffix('.xml')
        for line in source.findall('{*}coverage/{*}line'):
            nr = number(line, 'nr', 1)
            for hit in line.findall('{*}covered'):
                test = hit.attrib['by']
                if test in passed:
                    hits[test].add((file, nr))
        for node in [*source.findall('.//{*}method'), *source.findall('{*}function')]:
            if 'executableBranches' not in node.attrib:
                continue
            measured += 1
            missing = {}
            for kind in ('Branches', 'Paths'):
                if 'executable' + kind in node.attrib:
                    delta = number(node, 'executable' + kind) - number(node, 'executed' + kind)
                    if delta < 0:
                        raise ValueError(f'Invalid {kind} counts in {href}')
                    if delta:
                        missing[kind.lower()] = delta
            if missing:
                where = f"{file}:{number(node, 'start', 1)}"
                counts = ', '.join(f'{count} {key}' for key, count in missing.items())
                gaps.append(finding('decision-gap', where, f"{node.attrib['name']} missed {counts}", **missing))
    if not files:
        raise ValueError('No coverage detail files in index')
    gaps.sort(key=lambda gap: (-gap.get('branches', 0), -gap.get('paths', 0), gap['location']))
    groups = defaultdict(list)
    for test, lines in hits.items():
        if len(lines) >= 3:
            groups[frozenset(lines)].append(test)
    for lines, tests in groups.items():
        if len(tests) > 1:
            gaps.append(finding('same-lines', min(tests), f'{len(tests)} tests reached the same {len(lines)} lines',
                                tests=sorted(tests), lines=len(lines)))
    stats = dict(files=len(files), passing_tests=len(passed), tests_with_hits=len(hits),
                 methods_with_branch_data=measured)
    for kind in ('branches', 'paths'):
        totals = project.find('{*}directory/{*}totals/{*}' + kind)
        if totals is not None:
            total = number(totals, 'count')
            executed = number(totals, 'tested')
            if executed > total:
                raise ValueError(f'Invalid {kind} totals in index')
            stats[kind] = total
            stats[kind + '_missed'] = total - executed
            if 'filesWithoutData' in totals.attrib:
                stats[kind + '_files_without_data'] = number(totals, 'filesWithoutData')
    return stats, gaps


def read_json(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError(f'Expected an object in {path}')
    return data


def check_isolation(row, outcome, test):
    output = row.get('processOutput', '')
    if outcome == 'uncovered':
        return
    if outcome == 'killed':
        valid = re.search(r'^Tests: 1,', output, re.M) and re.search(
            r'^1\) ' + re.escape(test) + r'\s*$', output, re.M)
    else:
        valid = re.search(r'^OK \(1 test,', output, re.M)
    if not valid:
        raise ValueError(f'Cannot confirm an isolated mutation run for {test}')


def infection(path, test=None):
    data = read_json(path)
    stats = data['stats']
    findings = []
    outcomes = {}
    for key, count in [('escaped', 'escapedCount'), ('uncovered', 'notCoveredCount'),
                       ('killed', 'killedCount')]:
        rows = data[key]
        if not isinstance(rows, list) or len(rows) != stats[count]:
            raise ValueError(f'Incomplete Infection {key} detail. Use full logs with all mutations.')
        for row in rows:
            mutant = row['mutator']
            identity = row['id']
            if not identity or identity in outcomes:
                raise ValueError('Missing or repeated mutant ID')
            if test:
                check_isolation(row, key, test)
                # Infection IDs include locations but can survive a change in source text.
                signature = hashlib.sha256(json.dumps(mutant, sort_keys=True).encode()).hexdigest()
                outcomes[identity] = (key, signature)
            else:
                outcomes[identity] = key
            if key == 'killed':
                continue
            location = f"{mutant['originalFilePath']}:{mutant['originalStartLine']}"
            message = 'survived the tests' if key == 'escaped' else 'was never exercised'
            findings.append(finding('mutation-' + key, location, f"{mutant['mutatorName']} {message}", id=identity))
    total = stats['totalMutantsCount']
    if not total or total < len(outcomes):
        raise ValueError('Missing or inconsistent Infection mutation totals')
    summary = dict(total=total, killed=stats['killedCount'], escaped=stats['escapedCount'],
                   uncovered=stats['notCoveredCount'], other=total - len(outcomes))
    if summary['other']:
        findings.append(finding('mutation-incomplete', str(path),
                                f"{summary['other']} other outcomes. Check timeouts and errors.",
                                timeouts=stats.get('timeOutCount'), errors=stats.get('errorCount'),
                                skipped=stats.get('skippedCount'), static=stats.get('killedByStaticAnalysisCount')))
    return summary, findings, outcomes


def compare_mutations(runs):
    groups = defaultdict(list)
    names = set()
    paths = set()
    for junit_file, report in runs:
        root = ET.parse(junit_file).getroot()
        cases = list(root.iter('testcase'))
        if len(cases) != 1 or any(cases[0].find(tag) is not None for tag in ('error', 'failure', 'skipped')):
            raise ValueError(f'Expected a single successful test in {junit_file}')
        test = cases[0].attrib['class'] + '::' + cases[0].attrib['name']
        path = Path(report).resolve()
        if test in names or path in paths:
            raise ValueError('Supply a distinct test and Infection report for each run')
        names.add(test)
        paths.add(path)
        summary, _, outcomes = infection(path, test)
        if summary['other']:
            raise ValueError(f'Inconclusive mutation results for {test}. Check timeouts, errors and skipped mutants.')
        if not summary['killed']:
            continue
        groups[frozenset(outcomes.items())].append(test)
    return [finding('same-mutations', min(tests), f'{len(tests)} tests matched on {len(outcomes)} mutants',
                    tests=sorted(tests), mutants=len(outcomes))
            for outcomes, tests in groups.items() if len(tests) > 1]


def phpstan(path):
    data = read_json(path)
    if data['errors'] or data['totals']['errors']:
        raise ValueError('PHPStan reported analysis errors. Resolve them before importing findings.')
    rows = []
    for file, detail in data['files'].items():
        for item in detail['messages']:
            rows.append(finding('phpstan', f"{file}:{item['line']}", item['message'],
                                identifier=item.get('identifier')))
    if len(rows) != data['totals']['file_errors']:
        raise ValueError('PHPStan finding count disagrees with totals')
    return rows


def sonar(path):
    data = read_json(path)
    rows = data['issues']
    if not isinstance(rows, list) or len(rows) != data['paging']['total']:
        raise ValueError('Supply all SonarQube issues in a single export. Check pagination.')
    return [finding('sonar', f"{row['component']}:{row.get('line', '-')}", row['message'],
                    identifier=row['rule']) for row in rows
            if not row.get('resolution') and row.get('status') not in ('CLOSED', 'RESOLVED')]
