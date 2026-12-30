# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze new E8087 logarithm factor predictions before calling the reference."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
from math import isqrt
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_log_precision_exception import observe
from log_factor_fixed import coefficient, predict
from probe_binary_transcendentals import SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from log_pc53_reference import logarithm_offset
from probe_log_precision import near_boundary

J = 1 << 63


LIMIT = isqrt(2 * J * J)
LIMIT_P1 = 4 * J - isqrt(8 * J * J) - 1


def cases():
    rng = Random(0x80871583)
    for op, negative, pc, rc in product(('fyl2x', 'fyl2xp1'), range(2), (0, 2, 3), range(4)):
        one_plus = op == 'fyl2xp1'
        limit = LIMIT_P1 if one_plus else LIMIT + (1 if negative else -1)
        lo, hi = ((limit, 3 * J // 2 + 1) if negative and not one_plus else
                  (J if one_plus else 5 * J // 4, limit + 1))
        for family, sig in [('limit', limit), ('neighbor', limit + (1 if negative and not one_plus else -1)),
                            ('unit', hi - 1 if negative and not one_plus else lo),
                            ('underflow', rng.randrange(lo, hi)), ('random', rng.randrange(lo, hi)),
                            ('high-y', rng.randrange(lo, hi)),
                            *[('interior', rng.randrange(lo, hi)) for _ in range(16)]]:
            x = normal(-2 if one_plus else -negative, sig-J, negative if one_plus else 0)
            delta = logarithm_offset(x, one_plus)
            sy = rng.randrange(2)
            cw = 0x4f | pc << 8 | rc << 10 | rng.randrange(4) << 4 | rng.randrange(2) << 7
            mode = magnitude_rc(negative ^ sy, rc)
            if family in ('random', 'underflow', 'high-y'):
                bias = rng.randrange(1, 4) if family == 'underflow' else 32766 if family == 'high-y' else 16383
                y = normal(bias - 16383, rng.randrange(J), sy)
            else:
                y = normal(rng.randrange(-512, 512), near_boundary(coefficient(delta, pc), rng, pc, mode)-J, sy)
            value, flags, tag, c1 = predict(x, y, cw, one_plus)
            events = ['logarithm'] if flags & ~cw and not cw & 128 else []
            yield dict(family=family, operation=op, x=f'{x:020X}', y=f'{y:020X}',
                       exponent=-2, control=f'{cw:04X}', predicted=f'{value:020X}',
                       flags=flags, c1=c1, tag_expected=tag, expected_events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/check_log_precision_exception.py',
                            'tools/probe_log_factor_edge.py', 'tools/probe_log_precision.py',
                            'tools/probe_log_exponent58.py', 'tools/probe_fyl2xp1_unit_factor.py',
                            'verification/log_factor_fixed.py', 'verification/log_pc53_reference.py',
                            'verification/log_precision_reference.py', 'verification/log_tiny_normal_reference.py',
                            'verification/log_tiny_boundary_reference.py', 'verification/f2xm1_software_words_reference.py',
                            'verification/f2xm1_reconstruction_reference.py'))
    plan = canonical_json(list(cases()))
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(plan)
    ref = load_reference(start=0x75f00, segment_gap=240)
    results, counts = [], Counter()
    for row in json.loads(plan):
        x, y, cw = (int(row[k], 16) for k in ('x', 'y', 'control'))
        obs = observe(ref, row['operation'], x, y, cw)
        status = 0x3800 | row['flags'] | row['c1'] << 9
        matched = (obs['result'] == row['predicted'] and obs['tag'] == row['tag_expected']
                   and int(obs['sw'], 16) & 0x3a3f == status and obs['events'] == row['expected_events']
                   and obs['saved_control'] == row['control'])
        results.append(dict(row, **obs, matched=matched))
        counts[row['operation']] += 1
        counts['failures'] += not matched
        if not matched and counts['failures'] <= 2:
            print(results[-1], flush=True)
        if len(results) % 512 == 0:
            print(counts, flush=True)
    assert source_hashes(hashes) == hashes and plan == (out / 'plan.json').read_bytes()
    report = dict(schema='palim8087-log-factor-edge-v1', counts=counts, results=results,
                  passed=not counts['failures'], native_capture=False, source_sha256=hashes,
                  plan_sha256=sha256(plan).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'])
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(counts, flush=True)
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
