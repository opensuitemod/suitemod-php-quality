#!/usr/bin/env python3
"""Run the layout check from a source checkout."""

import runpy
import sys
from pathlib import Path

if __name__ == '__main__':
    sys.argv.insert(1, 'layout')
    runpy.run_path(str(Path(__file__).with_name('quality')), run_name='__main__')
