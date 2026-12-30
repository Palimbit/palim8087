# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the lower product boundary of the existing -78..-16 logarithm offsets."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from check_log_precision_exception import observe
from probe_log_exponent58 import operands
from log_precision_reference import DIVISION_BITS, fields
from log_tiny_boundary_reference import rounded_cell
from log_tiny_normal_reference import DIVISION, MASK


def predict(offset, y, cw):
    pc, rc = cw >> 8 & 3, cw >> 10 & 3
    sign = (y >> 79) ^ (offset < 0)
    mode = 3 - rc if sign and rc in (1, 2) else rc
    precision = DIVISION[pc][2]
    exponent, _, _, factor = fields(offset, *DIVISION_BITS[pc])
    scaled = factor * (1 << 65)
    assert scaled.denominator == 1
    value = scaled.numerator * (y & MASK)
    shift = value.bit_length() - precision
    base = exponent + (y >> 64 & 32767) + value.bit_length() - 129
    cell, c1 = rounded_cell(value, shift, mode)
    carry = int(cell == 1 << precision)
    tag = '3FFF'
    flags = 32
    if base + carry <= 0 and cw & 16:
        before = cell >> (1 - base)
        cell, _ = rounded_cell(value, shift + 1 - base, mode)
        c1 = int(cell > before)
        flags |= 16 if mode in (0, 3) else 0
        tag = 'BFFF' if cell else '7FFF'
        base = 0
    else:
        cell >>= carry
        base += carry
        if base <= 0:
            flags |= 16
            base += 0x6000
    return sign << 79 | base << 64 | cell << (64 - precision), flags, tag, c1


def plan():
    rng = Random(0x8087F363)
    for exponent, pc, rc, sx, um in product((-78, -64, -58, -32, -24, -16),
                                             (0, 2, 3), range(4), range(2), range(2)):
        precision = DIVISION[pc][2]
        for base in (1, 0, -2, max(1 + exponent, -precision)):
            magnitude = rng.choice((Fraction(1), Fraction(3, 2), Fraction(7, 4)))
            offset, tiny, whole = operands(exponent, magnitude, sx)
            y = normal(base - exponent - 16383, rng.randrange(1 << 63), rng.randrange(2))
            cw = 0xcf | pc << 8 | rc << 10 | um << 4 | rng.randrange(2) << 5
            value, flags, tag, c1 = predict(offset, y, cw)
            for op, x in (('fyl2xp1', tiny), ('fyl2x', whole)):
                if x is not None:
                    yield dict(operation=op, x=f'{x:020X}', y=f'{y:020X}', control=f'{cw:04X}',
                               exponent=exponent, base=base, predicted=f'{value:020X}',
                               flags=flags, tag_expected=tag, c1=c1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    sources = (*SOURCE_FILES, 'tools/check_log_precision_exception.py', 'tools/probe_log_exponent58.py',
               'tools/probe_log_offset_boundary.py', 'verification/log_tiny_normal_reference.py',
               'verification/log_tiny_boundary_reference.py', 'verification/log_precision_reference.py')
    hashes = source_hashes(sources)
    rows = list(plan())
    frozen = canonical_json(rows)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75f00, segment_gap=240)
    counts, results = Counter(), []
    for row in rows:
        x, y, cw = (int(row[k], 16) for k in ('x', 'y', 'control'))
        obs = observe(ref, row['operation'], x, y, cw)
        status = 0x3800 | row['flags'] | row['c1'] << 9
        matched = (obs['result'] == row['predicted'] and obs['tag'] == row['tag_expected']
                   and int(obs['sw'], 16) & 0x3a3f == status and not obs['events']
                   and obs['saved_control'] == row['control'])
        counts[row['operation']] += 1
        counts[row['operation'] + '-match'] += matched
        results.append(dict(row, **obs, matched=matched))
    assert source_hashes(sources) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-log-offset-boundary-scout-v1', counts=counts, results=results,
                  native_capture=False, rtl_tested=False, source_sha256=hashes,
                  plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'])
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(counts, flush=True)


if __name__ == '__main__':
    main()

