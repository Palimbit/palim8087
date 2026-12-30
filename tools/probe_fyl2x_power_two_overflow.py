# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the FYL2X power-of-two overflow rule with a relocated E8087."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from fyl2x_power_two_reference import J, evaluate
from load_reference import decode_extended


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')

    rng = Random(0x8087F1)
    low_words = set()
    for power, offset in product((-17, -3, 2, 3, 17), (-1, 0, 1)):
        y_exp = 16383 - (abs(power).bit_length() - 1) + offset
        if y_exp > 16383:
            continue
        center = (J << (16384 - y_exp)) // abs(power)
        for sig in {J, J+1, 2*J-1, *range(max(J, center-2), min(2*J, center+3))}:
            low_words.add((power, y_exp, sig))
    # Independent holdout, including both extreme exponents of X.
    for power in (-16382, -4095, -1, 1, 31, 8191, 16383):
        shift = abs(power).bit_length() - 1
        for y_exp in range(16382-shift, min(16384, 16385-shift)):
            low_words.add((power, y_exp, J+rng.getrandbits(63)))

    plan = []
    for (power, y_exp, sig), sy, pc, rc, om in product(
            sorted(low_words), range(2), (0,2,3), range(4), range(2)):
        x, y = normal(power,0), normal(y_exp,sig-J,sy)
        cw = 0xf7 | (pc << 8) | (rc << 10) | (om << 3)
        result, tag, flags, rejected = evaluate(x,y,pc,rc,bool(om))
        assert not rejected
        exact_overflow = abs(power * decode_extended(y)) >= Fraction(2)**16384
        wrapped, _, unmasked_flags, _ = evaluate(x,y,pc,rc,False)
        kind = 'exact-range' if exact_overflow else 'rounding-carry' if unmasked_flags & 8 else 'finite'
        assert not exact_overflow or unmasked_flags & 8
        plan.append(dict(operation='fyl2x', x=f'{x:020X}', y=f'{y:020X}', control=f'{cw:04X}',
                         region=kind, expected=f'{result:020X}', expected_flags=flags,
                         expected_tag=f'{0x3fff | (tag << 14):04X}', unmasked_result=f'{wrapped:020X}'))
    out.mkdir(parents=True)
    frozen = canonical_json(plan)
    (out/'plan.json').write_bytes(frozen)

    reference = load_reference(start=0x60010, segment_gap=64)
    rows = []
    for request in plan:
        row = dict(request, **observe(reference, request))
        assert row['result'] == row['expected'], row
        assert int(row['sw'],16) & 0x383f == 0x3800 | row['expected_flags'], row
        assert row['tag'] == row['expected_tag'], row
        rows.append(row)
    assert (out/'plan.json').read_bytes() == frozen
    sources = (*SOURCE_FILES, 'tools/probe_fyl2x_power_two_overflow.py',
               'verification/fyl2x_power_two_reference.py')
    counts = dict(Counter(row['region'] for row in rows))
    report = dict(schema='palim8087-fyl2x-power-two-overflow-e8087-v1', passed=True,
                  native_capture=False, counts=counts, plan_sha256=sha256(frozen).hexdigest(),
                  sources_sha256=source_hashes(sources),
                  linked_image_sha256=reference[1]['derived_image_sha256'], results=rows)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts)


if __name__ == '__main__':
    main()
