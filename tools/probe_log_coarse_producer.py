# SPDX-License-Identifier: GPL-3.0-or-later
"""Predict negative-offset PC53 logarithms from X and Y, without a fitted coefficient."""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from random import Random

from analyze_log_scale_transfer import chop
from build_storage import is_build_output
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_preproduct_neighbors import WITNESSES, scale_constant
from probe_log_signed_holdout import make_row, normal_state
from tangent_seed_reference import encode


def negative_coarse(exponent, magnitude):
    # -ln(1-a)/a has a positive series for 0 < a < 1. Bound its tail
    # after the quadratic term by a geometric series.
    a = magnitude * Fraction(2) ** exponent
    low = magnitude / 3 * (1 + a / 2 + a * a / 3)
    high = low + magnitude * a**3 / (12 * (1 - a))
    coarse = chop(low, 59)
    assert chop(high, 59) == coarse, 'coarse bin needs a tighter series bound'
    return coarse


def requests(rng):
    for exponent in (-78, -70, -67, -63, -60, -59, -58, -56, -54, -52, -48, -45, -44, -40, -36, -32):
        # Include coarse significand endpoints, full raw patterns and exactly
        # representable 1+X. The learned positive cases play no role here.
        sigs = {J, J + 2, 2 * J - 1, J + rng.getrandbits(63), J + rng.getrandbits(63)}
        if exponent >= -64:
            quantum = 1 << (-exponent - 1)
            sigs.add((J + rng.getrandbits(63)) // quantum * quantum)
        for significand in sorted(sigs):
            yield exponent, Fraction(significand, J), 'independent'
    yield -45, Fraction(WITNESSES[1] & (2 * J - 1), J), 'archived-counterexample'
    for exponent, mantissa in ((-59, 0x9400000000000000), (-45, 0x8D88800000000000)):
        yield exponent, Fraction(mantissa, J), 'equivalent-counterexample-neighbor'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    sources = (*SOURCE_FILES, 'tools/probe_log_coarse_producer.py', 'tools/probe_log_preproduct_neighbors.py',
               'tools/analyze_log_scale_transfer.py', 'tools/probe_log_rounding_order.py',
               'tools/probe_log_signed_holdout.py', 'tools/probe_log_exponent58.py',
               'tools/probe_log_intermediate_coefficient.py', 'tools/probe_fyl2xp1_unit_factor.py',
               'tools/probe_log_coefficient_holdout.py')
    hashes = source_hashes(sources)
    constant = scale_constant()
    rng = Random(0x8087_95C1)
    plan = []
    for exponent, magnitude, group in requests(rng):
        _, x, alternate = operands(exponent, magnitude, True)
        preproduct = negative_coarse(exponent, magnitude)
        coefficient = chop(preproduct * constant, 65)
        for rc, negative_y in product(range(4), (False, True)):
            sign = not negative_y
            mode = magnitude_rc(sign, rc)
            edge = (1, -1)[(rc + negative_y) % 2]
            significand = next_multiplier(coefficient, rng, mode) + edge
            y = normal(-105 if edge < 0 else 318, significand - J, negative_y)
            value = coefficient * abs(decode_extended(y)) * Fraction(2) ** exponent
            predicted = (sign << 79) | encode(value, 2, mode)
            plan.append(dict(request=make_row('fyl2xp1', x, y, rc),
                             equivalent=make_row('fyl2x', alternate, y, rc) if alternate is not None else None,
                             preproduct=str(preproduct), coefficient=str(coefficient),
                             predicted=f'{predicted:020X}', group=group))
    # The expected words for both instructions exist before executing E8087.
    reference = load_reference(start=0x66800, segment_gap=128)
    totals = Counter()
    rows = []
    for entry in plan:
        request, equivalent = entry['request'], entry['equivalent']
        result = observe(reference, request)
        matches = normal_state(result) and result['result'] == entry['predicted']
        totals['fyl2xp1'] += 1
        totals['fyl2xp1_matches'] += matches
        record = dict(entry, observed=result, matches=matches)
        if equivalent:
            second = observe(reference, equivalent)
            totals['fyl2x'] += 1
            totals['fyl2x_matches'] += normal_state(second) and second['result'] == entry['predicted']
            totals['equivalent_differences'] += second != result
            record['equivalent_observed'] = second
        rows.append(record)
    assert source_hashes(sources) == hashes
    report = dict(schema='palim8087-log-negative-coarse-producer-v1', native_capture=False,
                  sources_sha256=hashes, totals=totals, results=rows,
                  independent_subjects=len({entry['request']['x'] for entry in plan if entry['group'] == 'independent'}),
                  total_subjects=len({entry['request']['x'] for entry in plan}),
                  linked_image_sha256=reference[1]['derived_image_sha256'])
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(dict(totals), flush=True)


if __name__ == '__main__':
    main()
