# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze FYL2XP1 exponent-boundary predictions and compare with E8087 1.3."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from check_log_precision_exception import observe
from log_tiny_normal_reference import DIVISION, J, coefficient
from log_tiny_boundary_reference import evaluate_boundary


def inputs():
    rng = Random(0x8087F362)
    for pc, rc, sx, sy, um in product((0, 2, 3), range(4), range(2), range(2), range(2)):
        precision = DIVISION[pc][2]
        for base in (1, 0, -1, -2, -3, -11, 2 - precision, 1 - precision,
                     -precision, -precision - 1, -66, -127, -8192, -16381):
            exponent = rng.choice([e for e in (-79, -128, -129, -1024, -16382) if e < base])
            x = normal(exponent, rng.randrange(J), sx)
            y = normal(base - exponent - 16383, rng.randrange(J), sy)
            for pm, iem in ((1, 1), (0, 0), (0, 1), (1, 0)):
                cw = 0x4f | pc << 8 | rc << 10 | um << 4 | pm << 5 | iem << 7
                yield 'range', base, x, y, cw

        # Straddle the smallest normal and the preceding rounding thresholds.
        exponent = -128
        x = normal(exponent, 0, sx)
        e, factor = coefficient(x, pc)
        target = 1 << (129 - e + exponent)
        cw = 0xef | pc << 8 | rc << 10 | um << 4
        for distance in (0, target >> precision, target >> (precision + 1)):
            cut = (target - distance) // factor
            for delta in (-1, 0, 1):
                y = normal(-exponent - 16383, cut + delta - J, sy)
                yield 'promotion', 0, x, y, cw


def plan():
    for family, base, x, y, cw in inputs():
        word, flags, tag, c1 = evaluate_boundary(x, y, cw)
        events = ['logarithm'] if flags & ~cw and not cw & 128 else []
        yield dict(family=family, base=base, x=f'{x:020X}', y=f'{y:020X}', control=f'{cw:04X}',
                   predicted=f'{word:020X}', flags=flags, tag_expected=tag, c1=c1, expected_events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    sources = (*SOURCE_FILES, 'tools/check_log_precision_exception.py',
               'tools/probe_log_tiny_boundary.py', 'verification/log_tiny_normal_reference.py',
               'verification/log_tiny_boundary_reference.py')
    hashes = source_hashes(sources)
    rows = list(plan())
    frozen = canonical_json(rows)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75f00, segment_gap=240)
    counts, results = Counter(), []
    for index, row in enumerate(rows):
        x, y, cw = (int(row[k], 16) for k in ('x', 'y', 'control'))
        obs = observe(ref, 'fyl2xp1', x, y, cw)
        status = 0x3800 | row['flags'] | row['c1'] << 9
        matched = (obs['result'] == row['predicted'] and obs['tag'] == row['tag_expected']
                   and int(obs['sw'], 16) & 0x3a3f == status and obs['events'] == row['expected_events']
                   and obs['saved_control'] == row['control'])
        counts['total'] += 1
        counts['matched'] += matched
        results.append(dict(row, **obs, matched=matched))
        if not matched and counts['total'] - counts['matched'] <= 4:
            print(results[-1], flush=True)
        if (index + 1) % 512 == 0:
            print(counts, flush=True)
    assert source_hashes(sources) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-log-tiny-boundary-v1', counts=counts, results=results,
                  passed=counts['total'] == counts['matched'], native_capture=False, source_sha256=hashes,
                  plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'])
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(counts, flush=True)
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())

