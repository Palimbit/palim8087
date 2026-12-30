# SPDX-License-Identifier: GPL-3.0-or-later
"""Constrain test output to this checkout or dedicated Palim8087 G: builds."""
import os
from pathlib import Path


def is_build_output(output, root):
    output = Path(output).resolve()
    if output.is_relative_to((Path(root) / 'build').resolve()):
        return True
    storage = os.environ.get('BLUMACH_BUILD_ROOT')
    if not storage:
        return False
    base = Path(storage).resolve()
    if not base.is_dir() or not output.is_relative_to(base):
        return False
    parts = output.relative_to(base).parts
    return len(parts) >= 3 and parts[0].startswith('palim8087-') and parts[1] == 'build'
