"""Check PHPUnit discovery and portable cases without booting an application."""

import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


def owned_files(root):
    result = subprocess.run(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
        cwd=root, check=True, capture_output=True,
    )
    paths = {Path(os.fsdecode(item)) for item in result.stdout.split(b'\0') if item}
    return sorted(path for path in paths if (root / path).is_file() and (root / path).resolve() == root / path)


def contained(path, directory):
    return path == directory or directory in path.parents


def configured_tests(root, config, files):
    """Union the suites, applying exclusions within their own suite only."""
    directory = config.parent
    selected = set()
    errors = []
    phpunit = ET.parse(config).getroot()
    if phpunit.tag != 'phpunit':
        return selected, [f'{config.relative_to(root)}: expected a phpunit root element']
    suites = phpunit.findall('./testsuites/testsuite') or phpunit.findall('testsuite')
    if not suites:
        errors.append(f'{config.relative_to(root)}: no test suites configured')
    for suite in suites:
        members = set()
        exclusions = []
        for element in suite.findall('exclude'):
            value = (element.text or '').strip()
            if not value:
                errors.append(f'{config.relative_to(root)}: empty exclusion')
                continue
            excluded = (directory / value).resolve()
            exclusions.append(excluded)
        for element in suite.findall('directory'):
            target = (directory / (element.text or '').strip()).resolve()
            if not (element.text or '').strip() or not target.is_dir() or not contained(target, root):
                errors.append(f'{config.relative_to(root)}: missing or external test directory {element.text!r}')
                continue
            prefix = element.get('prefix', '')
            suffix = element.get('suffix') or 'Test.php'
            matches = {
                path for path in files if contained(path, target)
                and path.name.startswith(prefix) and path.name.endswith(suffix)
                and not any(contained(path, excluded) for excluded in exclusions)
            }
            for duplicate in sorted(matches & members):
                errors.append(f'{config.relative_to(root)}: duplicate selection of {duplicate.relative_to(root)}')
            members.update(matches)
        for element in suite.findall('file'):
            target = (directory / (element.text or '').strip()).resolve()
            if target not in files:
                errors.append(f'{config.relative_to(root)}: missing or external test file {element.text!r}')
            else:
                if target in members:
                    errors.append(f'{config.relative_to(root)}: duplicate selection of {target.relative_to(root)}')
                members.add(target)
        if not members:
            errors.append(f'{config.relative_to(root)}: empty suite {suite.get("name")!r}')
        for duplicate in sorted(members & selected):
            errors.append(f'{config.relative_to(root)}: test belongs to multiple suites: {duplicate.relative_to(root)}')
        selected.update(members)
    return selected, errors


def validate_cases(root, path, selected):
    label = str(path.relative_to(root))

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'duplicate JSON key {key!r}')
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError(f'nonstandard JSON number {value}')

    try:
        data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except (OSError, ValueError) as error:
        return [f'{label}: invalid JSON: {error}']
    fields = {'specification_version', 'rule', 'adapter', 'cases'}
    if not isinstance(data, dict) or set(data) != fields:
        return [f'{label}: expected exactly {sorted(fields)}']
    errors = []
    if type(data['specification_version']) is not int or data['specification_version'] != 1:
        errors.append(f'{label}: unsupported specification_version')
    if not isinstance(data['rule'], str) or not re.fullmatch(r'[a-z][a-z0-9.-]+', data['rule']):
        errors.append(f'{label}: rule must be a stable lowercase identifier')
    adapter = data['adapter']
    if (not isinstance(adapter, str) or '\0' in adapter or Path(adapter).is_absolute()
            or '..' in Path(adapter).parts or root / adapter not in selected):
        errors.append(f'{label}: adapter must be a discovered test in this package')
    cases = data['cases']
    if not isinstance(cases, list) or not cases:
        return errors + [f'{label}: cases must be a nonempty array']
    seen = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {'id', 'input', 'expected'}:
            errors.append(f'{label}: each case requires exactly id, input and expected')
            continue
        identity = case['id']
        if not isinstance(identity, str) or not re.fullmatch(r'[a-z][a-z0-9.-]+', identity):
            errors.append(f'{label}: invalid case ID {identity!r}')
        elif identity in seen:
            errors.append(f'{label}: duplicate case ID {identity!r}')
        else:
            seen.add(identity)
        if not isinstance(case['input'], dict) or not isinstance(case['expected'], dict):
            errors.append(f'{label}: {identity!r} input and expected must be objects')
    return errors


def check_repository(root):
    root = root.resolve()
    files = owned_files(root)
    absolute_files = {root / path for path in files}
    configs = [
        path for path in sorted(absolute_files) if path.name == 'phpunit.xml'
        or (path.name == 'phpunit.xml.dist' and path.with_name('phpunit.xml') not in absolute_files)
    ]
    selected = set()
    errors = []
    for config in configs:
        try:
            tests, problems = configured_tests(root, config, absolute_files)
        except (ET.ParseError, OSError, ValueError, LookupError, RuntimeError) as error:
            errors.append(f'{config.relative_to(root)}: {error}')
            continue
        selected.update(tests)
        errors.extend(problems)
        test_root = config.parent / 'tests'
        for path in files:
            if not path.name.endswith('Test.php'):
                continue
            absolute = root / path
            if contained(absolute, test_root) and absolute not in tests:
                errors.append(f'{path}: not discovered by {config.relative_to(root)}')
    specifications = [root / path for path in files if 'Specifications' in path.parts and path.suffix == '.json']
    for path in specifications:
        errors.extend(validate_cases(root, path, selected))
    if not configs:
        errors.append('no PHPUnit configuration found')
    return errors, len(selected), len(specifications)
