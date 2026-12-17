"""Check PHPUnit discovery, summarize Clover coverage or review test and analysis evidence."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

import clover
import layout
import review

VERSION = '1.1.0'


def inspect_layout(roots, as_json):
    results = []
    for root in dict.fromkeys(roots):
        try:
            root = root.resolve()
            errors, tests, packs = layout.check_repository(root)
        except subprocess.CalledProcessError as error:
            errors, tests, packs = [error.stderr.decode(errors='replace').strip()], 0, 0
        except (OSError, RuntimeError) as error:
            errors, tests, packs = [str(error)], 0, 0
        results.append({'root': str(root), 'tests': tests, 'packs': packs, 'errors': errors})
        if not as_json:
            print(f'{root.name}: {tests} test files, {packs} portable case packs')
            for error in errors:
                print(f'  ERROR: {error}', file=sys.stderr)
    if as_json:
        print(json.dumps(results))
    return int(any(result['errors'] for result in results))


def main():
    parser = argparse.ArgumentParser(prog='php-quality', description=__doc__)
    parser.add_argument('--version', action='version', version='%(prog)s ' + VERSION)
    commands = parser.add_subparsers(dest='command', required=True)
    check = commands.add_parser('layout', help='check PHPUnit selection and JSON case packs')
    check.add_argument('repositories', nargs='*', default=[Path.cwd()], type=Path, help='Git checkout (default: .)')
    coverage = commands.add_parser('coverage', help='rank missed statements in PHPUnit Clover XML')
    coverage.add_argument('report', type=Path)
    advisory = commands.add_parser('review', help='review test behavior and import analysis reports')
    review.configure(advisory)
    for subcommand in (check, coverage, advisory):
        subcommand.add_argument('--json', action='store_true', help='emit machine-readable results')
    args = parser.parse_args()
    if args.command == 'layout':
        return inspect_layout(args.repositories, args.json)
    if args.command == 'review':
        try:
            report = review.run(args)
        except (ET.ParseError, OSError, ValueError, LookupError, TypeError, AttributeError,
                subprocess.CalledProcessError, RuntimeError) as error:
            parser.error(f'Cannot review input: {error}')
        if args.json:
            print(json.dumps(report))
        else:
            review.display(report)
        return 0
    try:
        report = clover.summarize(args.report)
    except (ET.ParseError, OSError, ValueError, LookupError) as error:
        parser.error(f'{args.report}: {error}')
    if args.json:
        print(json.dumps(report))
    else:
        clover.display(report)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
