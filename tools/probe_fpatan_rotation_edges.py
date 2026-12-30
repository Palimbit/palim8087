# SPDX-License-Identifier: GPL-3.0-or-later
"""Use exact angle decompositions to separate FPATAN rotations from residuals."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path

from binary_transcendental_reference import atan_bounds
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fpatan_rotation_anchors import reconstruct
from tangent_seed_reference import encode

J = 1 << 63


def angle_inputs(indices):
    ratio = Fraction(0)
    for index in reversed(indices):
        step = Fraction(1, 1 << index)
        ratio = (ratio + step) / (1 - ratio * step)
    if ratio >= 1 or max(ratio.numerator.bit_length(), ratio.denominator.bit_length()) > 63:
        return None
    numer, denom = (word << (64 - word.bit_length()) for word in (ratio.numerator, ratio.denominator))
    gap = ratio.denominator.bit_length() - ratio.numerator.bit_length()
    return denom, numer, gap


def plan():
    selections = [(index,) for index in range(1, 17)]
    selections.extend(combinations((1, 2, 4, 7, 12, 15), 2))
    selections.extend(((1, 7, 14), (2, 8, 13), (4, 9, 15), (7, 10, 15), (2, 5, 9, 15)))
    for indices in selections:
        seed = angle_inputs(indices)
        if seed is None:
            continue
        a, b0, gap = seed
        for change in (-1, 0, 1):
            current_gap = gap
            b = b0 + change
            if b < J:
                current_gap += 1
                b <<= 1
            q = Fraction(b, a << current_gap)
            lo, hi = atan_bounds(q)
            mathematical = encode(lo, 3, 0)
            assert mathematical == encode(hi, 3, 0)
            x_fixed, y_fixed = Fraction(a, J), Fraction(b, J << current_gap)
            split, factors = reconstruct(x_fixed, y_fixed, 'split', 'nearest', 67, False, 15)
            for exponent, (pc, rc) in product((0, 105), ((0, 0), (2, 0), (3, 0), (3, 1))):
                x, y = normal(exponent, a-J), normal(exponent-current_gap, b-J)
                yield dict(operation='fpatan', x=f'{x:020X}', y=f'{y:020X}',
                           gap=current_gap, pc=pc, rc=rc, factors=indices, offset=change,
                           control=f'{0xff | pc << 8 | rc << 10:04X}', mathematical=f'{mathematical:020X}',
                           modeled_factors=factors, split=f'{encode(split, 3, 0):020X}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    paths = (*SOURCE_FILES, 'tools/probe_fpatan_rotation_edges.py', 'tools/probe_fpatan_rotation_anchors.py')
    hashes = source_hashes(paths)
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x60200, segment_gap=80)
    stats = {}
    anchors = {}
    results = []
    for row in json.loads(frozen):
        obs = observe(ref, row)
        status = obs['tag'] == '3FFF' and int(obs['sw'], 16) & 0x383f == 0x3820
        group = stats.setdefault(f"pc{row['pc']}/factors{len(row['factors'])}/delta{row['offset']}", Counter())
        group['observations'] += 1
        group['status'] += status
        group['mathematical-nearest64'] += obs['result'] == row['mathematical']
        group['split-nearest67'] += obs['result'] == row['split']
        key = tuple(row['factors']), row['offset'], row['control']
        anchors.setdefault(key, set()).add((obs['result'], obs['tag'], obs['sw']))
        results.append(dict(row, **obs))
    assert source_hashes(paths) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-fpatan-rotation-edges-v1', native_capture=False,
                  sources_sha256=hashes, plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'], observations=len(results),
                  scale_pairs=len(anchors), unequal_scale_pairs=sum(len(pair) != 1 for pair in anchors.values()),
                  groups=stats, results=results)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(len(results), len(anchors), report['unequal_scale_pairs'], stats, flush=True)


if __name__ == '__main__':
    main()
