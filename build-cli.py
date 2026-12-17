#!/usr/bin/env python3
"""Build a reproducible Python zip application with no third-party dependencies."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo

root = Path(__file__).resolve().parent
target = Path('php-quality')
with target.open('wb') as stream:
    stream.write(b'#!/usr/bin/env python3\n')
    with ZipFile(stream, 'w') as archive:
        for path in [root / 'LICENSE', root / 'quality/inspect.php', *sorted((root / 'quality').glob('*.py'))]:
            archive.writestr(ZipInfo(path.name), path.read_bytes())
target.chmod(0o755)
