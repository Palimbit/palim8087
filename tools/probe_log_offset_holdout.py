# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze independent small-logarithm product cases across every reachable offset."""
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
from probe_log_offset_boundary import predict
from log_pc53_reference import logarithm_offset
from log_range_reference import offset_exponent


def cases():
    # The guard at biased sum one used to reject these four exact inputs.
    for cw in (0x00ff, 0x02df, 0x03ff, 0x02ff):
        yield 'old-guard', 'fyl2xp1', normal(-16, 1), normal(17 - 16383, 0), cw

    rng = Random(0x8087F364)
    for exponent, pc, rc, negative in product(range(-78, -15), (0, 2, 3), range(4), range(2)):
        # Vary mask combinations independently of PC and sign.
        um, pm, iem, sy = (rng.randrange(2) for _ in range(4))
        cw = 0x4f | pc << 8 | rc << 10 | um << 4 | pm << 5 | iem << 7
        bias = rng.choice((1, 2, -exponent - 1, -exponent, 1 - exponent, rng.randrange(1, 2 - exponent)))
        y = normal(bias - 16383, rng.randrange(1 << 63), sy)
        x = normal(exponent, rng.randrange(1 << 63), negative)
        yield 'significand', 'fyl2xp1', x, y, cw
        # The grid below 1 has one additional bit relative to the grid above.
        bits = 63 + negative + exponent
        if bits >= 0:
            fraction = Fraction(rng.randrange(1 << bits), 1 << bits)
            _, _, whole = operands(exponent, 1 + fraction, negative)
            assert whole is not None
            yield 'near-one', 'fyl2x', whole, y, cw


def plan():
    for family, operation, x, y, cw in cases():
        one_plus = operation == 'fyl2xp1'
        offset = logarithm_offset(x, one_plus)
        exponent = offset_exponent(x, one_plus)
        assert -78 <= exponent <= -16
        word, flags, tag, c1 = predict(offset, y, cw)
        events = ['logarithm'] if flags & ~cw and not cw & 128 else []
        yield dict(family=family, operation=operation, x=f'{x:020X}', y=f'{y:020X}',
                   exponent=exponent, base=exponent + (y >> 64 & 32767), control=f'{cw:04X}',
                   predicted=f'{word:020X}', flags=flags, tag_expected=tag, c1=c1,
                   expected_events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    sources = (*SOURCE_FILES, 'tools/check_log_precision_exception.py', 'tools/probe_log_exponent58.py',
               'tools/probe_log_offset_boundary.py', 'tools/probe_log_offset_holdout.py',
               'verification/log_tiny_normal_reference.py', 'verification/log_tiny_boundary_reference.py',
               'verification/log_precision_reference.py', 'verification/log_range_reference.py',
               'verification/log_pc53_reference.py')
    hashes = source_hashes(sources)
    rows = list(plan())
    frozen = canonical_json(rows)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75c00, segment_gap=192)
    results, counts = [], Counter()
    for index, row in enumerate(rows):
        x, y, cw = (int(row[k], 16) for k in ('x', 'y', 'control'))
        obs = observe(ref, row['operation'], x, y, cw)
        status = 0x3800 | row['flags'] | row['c1'] << 9
        matched = (obs['result'] == row['predicted'] and obs['tag'] == row['tag_expected']
                   and int(obs['sw'], 16) & 0x3a3f == status and obs['events'] == row['expected_events']
                   and obs['saved_control'] == row['control'])
        results.append(dict(row, **obs, matched=matched))
        counts[row['operation']] += 1
        counts['failures'] += not matched
        if not matched and counts['failures'] <= 3:
            print(results[-1], flush=True)
        if (index + 1) % 512 == 0:
            print(counts, flush=True)
    assert source_hashes(sources) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-log-offset-holdout-v1', counts=counts, results=results,
                  passed=not counts['failures'], native_capture=False, source_sha256=hashes,
                  plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'])
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(counts, flush=True)
    return int(not report['passed'])


if __name__ == '__main__':
    raise SystemExit(main())
