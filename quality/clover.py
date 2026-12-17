"""Read PHPUnit Clover metrics and rank uncovered statements without opening source files."""

from itertools import groupby
from pathlib import Path
from xml.etree import ElementTree as ET


def number(node, key, minimum=0):
    value = node.get(key, '')
    if not value.isascii() or not value.isdecimal() or int(value) < minimum:
        raise ValueError(f'Invalid or missing {key} on <{node.tag}>')
    return int(value)


def counts(node):
    metrics = node.find('metrics')
    if metrics is None:
        raise ValueError(f'Missing metrics for {node.get("name", node.tag)}')
    total = number(metrics, 'statements')
    covered = number(metrics, 'coveredstatements')
    if covered > total:
        raise ValueError('Covered statements exceed total statements')
    return covered, total


def summarize(report):
    root = ET.parse(report).getroot()
    if root.tag != 'coverage' or len(root.findall('project')) != 1:
        raise ValueError('Expected one PHPUnit Clover project')
    project = root.find('project')
    covered, total = counts(project)
    if not total:
        raise ValueError('No executable statements in report. Check the PHPUnit source filter.')

    gaps = []
    seen = set()
    file_total = file_covered = 0
    for node in project.iter('file'):
        name = node.get('name', '').strip()
        if not name or name in seen:
            raise ValueError(f'Missing or duplicate file name: {name!r}')
        seen.add(name)
        hits, size = counts(node)
        file_total += size
        file_covered += hits
        # PHPUnit can emit a method instead of a statement at the same line.
        # Only the metrics include every executable line.
        lines = {}
        for line in node.iterfind("line[@type='stmt']"):
            position = number(line, 'num', 1)
            if position in lines:
                raise ValueError(f'Duplicate statement in {name} at line {position}')
            lines[position] = number(line, 'count') > 0
        missed = size - hits
        locations = sorted(n for n, hit in lines.items() if not hit)
        if len(locations) > missed or sum(lines.values()) > hits:
            raise ValueError(f'Statement counts disagree with metrics for {name}')
        if missed:
            path = Path(name)
            if path.is_relative_to(Path.cwd()):
                name = str(path.relative_to(Path.cwd()))
            gaps.append({'file': name, 'missed': missed, 'lines': locations,
                         'unlocated': missed - len(locations)})
    if (file_covered, file_total) != (covered, total):
        raise ValueError('File totals disagree with project metrics. Supply a complete PHPUnit Clover report.')
    gaps.sort(key=lambda gap: (-gap['missed'], gap['file']))
    return {'covered': covered, 'total': total, 'missed': total - covered, 'gaps': gaps}


def ranges(lines):
    for _, group in groupby(enumerate(lines), key=lambda item: item[1] - item[0]):
        numbers = [n for _, n in group]
        yield str(numbers[0]) if len(numbers) == 1 else f'{numbers[0]}-{numbers[-1]}'


def display(report):
    # PHPUnit truncates percentages so that partial coverage never displays as 100%.
    percent = report['covered'] * 10000 // report['total']
    print(f"{report['covered']}/{report['total']} statements covered "
          f"({percent // 100}.{percent % 100:02d}%), {report['missed']} missed")
    for gap in report['gaps']:
        locations = list(ranges(gap['lines']))
        if gap['unlocated']:
            locations.append(f"{gap['unlocated']} without a line number")
        print(f"  {gap['missed']:>4} missed  {gap['file']}  {', '.join(locations)}")
