# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure the PC53 FPATAN correction within fixed quotient cells."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

J = 1 << 63
SCALE = 1 << 52


def quotient_cells():
    rng = Random(0x8087_53C3)
    for gap in range(23, 32):
        divisors = [J, J + 1, 0x97B9998BEE411E6D, 2 * J - 1,
                    rng.randrange(J, 2 * J) | 1, rng.randrange(J, 2 * J) | 1]
        for index, a in enumerate(divisors):
            approximate = (J + J//8, J + J//4, 0xDF40C8F2AF8D2A22,
                           2 * J - J//8, rng.randrange(J + 1, 2 * J), a)[index]
            q = approximate * SCALE // a
            start = (q * a + SCALE - 1) // SCALE
            end = ((q + 1) * a - 1) // SCALE
            if not J <= start < end < 2 * J:
                continue
            yield gap, a, q, start, end


def classify(reference, a, b, gap, q, anchor, rounding):
    x, y = normal(anchor, a-J), normal(anchor-gap, b-J)
    row = dict(operation='fpatan', x=f'{x:020X}', y=f'{y:020X}', gap=gap,
               control=f'{0x2ff | rounding << 10:04X}', rc=rounding)
    obs = observe(reference, row)
    word = int(obs['result'], 16)
    assert obs['tag'] == '3FFF' and int(obs['sw'], 16) & 0x383f == 0x3820
    observed_scale = (word >> 64) == 16381-gap and (word & 127) == 0
    delta = ((word & (2*J-1)) >> 7) - q if observed_scale else None
    return delta, dict(row, **obs, cell=q, difference_from_division=delta,
                       cell_offset=str(Fraction(b * SCALE - q * a, a)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    paths = (*SOURCE_FILES, 'tools/probe_fpatan_residue_cells.py')
    hashes = source_hashes(paths)
    ref = load_reference(start=0x60280, segment_gap=96)
    stats = Counter()
    results = []
    cells = []
    for gap, a, q, start, end in quotient_cells():
        sampled = {}
        def sample(b, anchor=0, rc=0):
            key = b, anchor, rc
            if key not in sampled:
                sampled[key], row = classify(ref, a, b, gap, q, anchor, rc)
                results.append(row)
            return sampled[key]

        # Search for the first unchanged quotient in this cell. Independent
        # offset samples and a scale replay also check the search hypothesis.
        left, right = start, end
        if sample(left) == -1 and sample(right) == 0:
            while right-left > 1:
                middle = (left + right)//2
                last = sample(middle)
                if last == -1:
                    left = middle
                elif last == 0:
                    right = middle
                else:
                    break
        check = set((start, end, left, right))
        check.update(start + (end-start)*i//6 for i in range(1,6))
        for b in sorted(check):
            sample(b)
        for b in sorted({start, left, right}):
            expected = sample(b)
            for anchor, rc in ((gap-16382,0), (16383,0), (0,3)):
                if sample(b, anchor, rc) != expected:
                    stats['inconsistent_scale_or_rc'] += 1
        low, high = left, right
        prediction_lo = Fraction(left * SCALE - q*a,a)
        prediction_hi = Fraction(right * SCALE - q*a,a)
        at_left, at_right = sample(left),sample(right)
        if at_left == -1 and at_right == 0 and high-low == 1:
            stats['resolved_cuts'] += 1
        monotonic = all((sample(b) in (0,-1)) and (b <= low or sample(b)==0)
                        and (b >= high or sample(b)==-1) for b in check) if high-low<=1 else None
        if monotonic is False:
            stats['nonmonotonic'] += 1
        angle_correction = Fraction(q,SCALE)**3 * SCALE / (3 * (1 << (2*gap)))
        cells.append(dict(gap=gap, divisor=f'{a:016X}', cell=q, unit_width=end-start,
                          transition_left=at_left, transition_right=at_right, monotonic=monotonic,
                          cut_left=str(prediction_lo), cut_right=str(prediction_hi),
                          cubic_delta_in_cells=float(angle_correction)))
    assert source_hashes(paths) == hashes
    for row in results:
        stats['observations'] += 1
        stats[f"gap{row['gap']}/{row['difference_from_division']}"] += 1
    report = dict(schema='palim8087-fpatan-pc53-residue-cells-v1', native_capture=False,
                  linked_image_sha256=ref[1]['derived_image_sha256'], sources_sha256=hashes,
                  plan_sha256=sha256(canonical_json(list(quotient_cells()))).hexdigest(),
                  counts=stats, cells=cells, results=results)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(cells), dict(stats), flush=True)


if __name__ == '__main__':
    main()
