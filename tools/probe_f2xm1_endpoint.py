# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify the tight upper endpoint of masked minimum-exponent F2XM1."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from f2xm1_division_exact_reference import DIVISORS, INTEGER_BIT
from f2xm1_endpoint_reference import TIGHT_UPPER, selection as tight_selection
from f2xm1_full_narrow_reference import UPPER, selection
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS
from probe_f2xm1_directed_conditions import observe
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes

def classify(before, after):
    if before[0] is not None:
        assert before[0] == after[0], (before, after)
    if before[1] is not None:
        assert before[1] == after[1], (before, after)
    if before == after:
        return 'existing' if before[0] is not None else 'diagnostic'
    return 'new-word' if before[0] is None else 'new-c1'


def plan():
    rng = Random(0x8087_138385)
    for pc, bits in PRECISIONS.items():
        quantum = 1 << (136 - bits)
        least = INTEGER_BIT * UPPER // quantum + 1
        limit = NORMAL_PRODUCT // quantum
        cases = defaultdict(list)
        fractions = set(range(DIVISORS[0] - 4, DIVISORS[0] + 5))
        units = rng.sample(range(least, limit), 4096) + [least, limit - 1]
        for unit in units:
            for quarter in (0, 1, 2, 3):
                threshold = (unit * 4 + quarter) * quantum // 4
                for upper in (UPPER, TIGHT_UPPER):
                    anchor = threshold // upper
                    fractions.update(range(anchor - 1, anchor + 3))
        for fraction in sorted(fractions):
            if not INTEGER_BIT <= fraction <= DIVISORS[-1] + 3:
                continue
            raw = (1 << 64) | fraction
            for rc in range(4):
                before = selection(raw, rc, pc)
                after = tight_selection(raw, rc, pc)
                family = classify(before, after)
                cases[rc, family].append((raw, after, before))
        for (rc, family), group in sorted(cases.items()):
            for raw, after, before in rng.sample(group, min(len(group), 16 if family.startswith('new') else 4)):
                previous, previous_c1 = before
                candidate, candidate_c1 = after
                yield dict(raw=f'{raw:020X}', pc=pc, rc=rc, group=family,
                           cw=f'{0xff | pc << 8 | rc << 10:04X}',
                           previous=f'{previous:020X}' if previous is not None else None,
                           previous_c1=previous_c1,
                           candidate=f'{candidate:020X}' if candidate is not None else None,
                           candidate_c1=candidate_c1, pool=len(group))


def quantize(value, rc):
    if rc == 0:
        return round(value)
    if rc == 2:
        return -(-value.numerator // value.denominator)
    return value.numerator // value.denominator


def exact_check(raw, pc, rc, word, direction):
    """Check both exact reciprocals and all intermediate binary grids."""
    bits = PRECISIONS[pc]
    shift = 64 - bits
    count = 0
    sig = raw & ((1 << 64) - 1)
    for divisor in DIVISORS:
        value = Fraction(sig << (63 - shift), divisor)
        for finer in range(66 - bits):
            first = Fraction(quantize(value * (1 << finer), rc), 1 << finer) if finer else value
            final = quantize(first, rc)
            assert final << shift == word, (raw, pc, rc, divisor, finer)
            assert direction is None or final - int(first) == direction, (raw, pc, rc, divisor, finer)
            count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/probe_f2xm1_endpoint.py',
                            'tools/probe_f2xm1_directed_conditions.py',
                            'verification/f2xm1_full_narrow_reference.py', 'verification/f2xm1_endpoint_reference.py'))
    requests = list(plan())
    frozen = canonical_json(requests)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75e00, segment_gap=192)
    results, failures, counts = [], [], Counter()
    checks = 0
    for row in requests:
        a, b = (observe(ref, row, bit) for bit in (0, 1))
        assert a == b, row
        family = row['group']
        counts[family] += 1
        if row['candidate'] is not None:
            mismatch = a['result'] != row['candidate'] or a['tags'] != 'BFFF'
            mismatch |= a['flags'] != (48 if row['rc'] in (0, 3) else 32)
            mismatch |= row['candidate_c1'] is not None and row['candidate_c1'] != a['c1']
            if mismatch:
                failures.append(dict(row, observed=a))
            checks += exact_check(int(row['raw'], 16), row['pc'], row['rc'],
                                  int(row['candidate'], 16), row['candidate_c1'])
        results.append(dict(row, observed=a))
    assert source_hashes(hashes) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-f2xm1-endpoint-v1', passed=not failures, native_capture=False,
                  plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes,
                  linked_image_sha256=ref[1]['derived_image_sha256'],
                  upper_coeff=f'{TIGHT_UPPER:018X}', sample=len(results), exact_checks=checks,
                  counts=counts, results=results, failures=failures)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(counts, len(failures), 'disagreements, exact rational checks:', checks, flush=True)


if __name__ == '__main__':
    main()
