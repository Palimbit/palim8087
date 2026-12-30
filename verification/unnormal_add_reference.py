# SPDX-License-Identifier: GPL-3.0-or-later
"""S-70 normal-dominant add/sub fixtures; rational values, no chip answers."""
import json
from pathlib import Path
import random
from arithmetic_reference import evaluate


def pairs():
    one = 1 << 63
    values = []
    for leading in range(1, 64):
        for normal_exponent in (1, 16383, 32766):
            offset = (-68, -1, 0, 1)[(leading+normal_exponent) % 4]
            raw_exponent = max(1, min(32766, normal_exponent+offset+leading))
            sig = ((1 << 64)-1) >> leading
            normal_sig = (one, one+1, (1 << 64)-1)[leading % 3]
            values.append(((normal_exponent << 64) | normal_sig, (raw_exponent << 64) | sig))
        # Every leading-zero count at the gradual-underflow boundary, including
        # exact minimum quantum after subtraction and a subnormal working exponent.
        values.append(((1 << 64) | one, (1 << 64) | (((1 << 64)-1) >> leading)))
    for precision in (24, 53, 64):
        for adjustment in (-1, 0, 1):
            exponent = 16383-precision+5
            values.append(((16383 << 64) | one, (exponent << 64) | ((1 << 58)+adjustment)))
    rng = random.Random(0x8087add)
    for _ in range(32):
        leading = rng.randrange(1, 64)
        exponent = rng.randrange(1, 32767)
        values.append(((exponent << 64) | one | rng.getrandbits(63),
                       (min(32766, exponent+leading-1) << 64) | (rng.getrandbits(64-leading) or 1)))
    # Domain boundaries: equal values with different encodings; unnormal
    # dominates; both unnormal; pseudo-zero; raw denormal. No guessed result.
    values += [((16383 << 64) | one, (16384 << 64) | (one >> 1)),
               ((16383 << 64) | one, (16385 << 64) | (one >> 1)),
               ((16383 << 64) | (one >> 1), (16382 << 64) | (one >> 2)),
               ((16383 << 64) | one, 16383 << 64),
               ((16383 << 64) | one, 1)]
    return values


def pack(fields):
    result = 0
    for value, width in fields:
        assert 0 <= value < 1 << width
        result = (result << width) | value
    return result


def primitive_vectors():
    for index, (a, b) in enumerate(pairs()):
        for signs in range(4):
            x, y = a | ((signs & 1) << 79), b | ((signs >> 1) << 79)
            for reverse in range(2):
                aa, bb = (y, x) if reverse else (x, y)
                for op in range(4):
                    for pc in (0, 2, 3):
                        for rc in range(4):
                            masks = (63, 47, 55, 31)[(index+signs+reverse+op+pc+rc) % 4]
                            payload, tag, flags, unsupported, increased = evaluate(op, aa, bb, pc, rc, masks)
                            yield pack([(op, 2), (aa, 80), (bb, 80), (pc, 2), (rc, 2), (masks, 6),
                                        (payload, 80), (tag, 2), (flags, 6), (unsupported, 1), (increased, 1)])


def slice_vectors():
    root = Path(__file__).resolve().parents[1]
    rows = json.loads((root / 'verification/arithmetic-encodings.json').read_text())['rows']
    rows = [row for row in rows if row['operation'] < 2]
    selected = pairs()[::5]+pairs()[-5:]
    for index, (a, b) in enumerate(selected):
        # Raw denormals require a separate D policy; their primitive boundary
        # stays covered, while memory-source denormals use check_memory.py.
        if b == 1:
            continue
        a |= (index % 2) << 79
        b |= ((index // 2) % 2) << 79
        for row in rows:
            for pc in (0, 2, 3):
                for rc in range(4):
                    masks = (63, 47, 55, 31)[(index+pc+rc) % 4]
                    cw = 0xc0 | masks | (pc << 8) | (rc << 10)
                    aa, bb = (b, a) if row['reverse'] else (a, b)
                    payload, tag, flags, unsupported, _ = evaluate(row['operation'], aa, bb, pc, rc, masks)
                    opcode = (int(row['opcode'], 16) << 8) | 0xc0 | (row['reg'] << 3) | 1
                    yield pack([(a, 80), (b, 80), (opcode, 16), (cw, 16), (payload, 80),
                                (tag, 2), (flags, 6), (unsupported, 1),
                                (row['destination_indexed'], 1), (row['pop'], 1)])
