#!/usr/bin/env python3
"""Compare local QA pins to upstream releases without editing any checkout."""
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def output(*args):
    return subprocess.check_output(args, text=True, timeout=120).strip()


def compare(tool, current, upstream):
    if current == upstream:
        print(f'{tool} is current ({current})')
    else:
        print(f'Review {tool} {current} -> {upstream}')


def images():
    for source, tag in [('compose.yaml', 'sonarqube:community'), ('scan', 'sonarsource/sonar-scanner-cli')]:
        text = (HERE / source).read_text()
        digest = re.search(re.escape(tag) + r'@(sha256:[a-f0-9]{64})', text)
        if not digest:
            raise SystemExit(f'Cannot locate the {tag} pin in {source}')
        latest = output('docker', 'buildx', 'imagetools', 'inspect', tag, '--format', '{{.Manifest.Digest}}')
        compare(tag, digest[1], latest)


if __name__ == '__main__':
    images()
