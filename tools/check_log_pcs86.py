# SPDX-License-Identifier: GPL-3.0-or-later
"""Run FYL2X/FYL2XP1 in the sequencer with answers measured on the PCS 86 8087.

Same method as check_fpatan_pcs86.py: the expected word, tag, flags, TOP and C1
are physical, and rows outside the documented domain are counted apart.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'verification'))
from check_fpatan_pcs86 import arguments, cases, number, run, vector
from compare_pcs86_e8087 import word
from log_physical_reference import admitted


def row(case):
    memory = bytes.fromhex(case['memory'])
    x, y, tags = number(memory, 14), number(memory, 24), word(memory, 4)
    one_plus, top = case['name'] == 'FYL2XP1', word(memory, 2) >> 11 & 7
    true_tag = lambda v: int(v & ((1 << 79) - 1) == 0)
    given = tags >> 2 * top & 3, tags >> 2 * ((top + 1) % 8) & 3
    if not admitted(x, y, one_plus):
        group = 'special'
    elif given != (true_tag(x), true_tag(y)):
        group = 'forced-tag'
    else:
        group = 'zero' if 1 in given else 'documented'
    return dict(vector(case), opcode=0xd9f9 if one_plus else 0xd9f1, group=f"{case['name']}/{group}")


if __name__ == '__main__':
    a = arguments(__doc__)
    kept, skipped = cases(a.texts, ('FYL2X', 'FYL2XP1'))
    run(a, [row(case) for case in kept], skipped, [], 'palim8087-logarithm-physical-check-v1')
