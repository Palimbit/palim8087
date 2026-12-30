# SPDX-License-Identifier: GPL-3.0-or-later
"""Test the small-angle PC53 FPATAN correction on both sides of quotient cells."""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import atan_bounds
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

J = 1 << 63


@lru_cache(None)
def models(a, b, gap):
    ratio = Fraction(b, a << gap)
    scale = 1 << (52 + gap)
    lower, upper = atan_bounds(ratio)
    result = {
        'quotient': int(scale * ratio),
        'arctangent': int(scale * lower),
        'cubic': int(scale * (ratio - ratio**3 / 3)),
        'pade': int(scale * ratio / (1 + ratio**2 / 3)),
    }
    assert result['arctangent'] == int(scale * upper)
    return {key: f'{(((16381-gap) << 64) | (term << 7)):020X}' for key, term in result.items()}


def plan():
    rng = Random(0x8087_31A7)
    for gap in (14, 15, 16, 24, 25, 26, 27, 28, 29, 30, 31):
        pairs = {(J, J): 'equal', (J, J + 1): 'equal-plus', (J + 1, J): 'equal-minus',
                 (J, 2*J - 1): 'endpoint', (2*J - 1, J): 'endpoint'}
        for _ in range(7):
            a = rng.randrange(J + 1, 2 * J) | 1
            b = rng.randrange(J, 2 * J)
            pairs[a, b] = 'random'
            inverse = pow(1 << 52, -1, a)
            for remainder in (-1, 1):
                edge = (inverse * remainder) % a
                if edge < J:
                    edge += a
                if edge < 2 * J:
                    pairs[a, edge] = 'quotient-boundary'
            guess = b * Fraction(1 << 52, a)
            cell = int(guess)
            # Invert arctan(q) to the needed precision with tan(z)=z+z^3/3+...
            # The exact arctangent interval still certifies each predicted cell.
            if gap >= 24:
                z = Fraction(cell, 1 << (52 + gap))
                center = int((a << gap) * (z + z**3/3))
                for near in (center, center + 1):
                    if J <= near < 2*J:
                        pairs[a, near] = 'arctangent-boundary'
        for (a, b), family in sorted(pairs.items()):
            exponent = rng.choice((gap - 16382, 16383, 0))
            x, y = normal(exponent, a-J), normal(exponent-gap, b-J)
            for rc in range(4):
                yield dict(operation='fpatan', x=f'{x:020X}', y=f'{y:020X}', gap=gap,
                           family=family, rc=rc, control=f'{0x2ff | rc << 10:04X}',
                           predicted=models(a, b, gap))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    paths = (*SOURCE_FILES, 'tools/probe_fpatan_pc53_correction.py')
    hashes = source_hashes(paths)
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x60100, segment_gap=96)
    counts = {}
    results = []
    for row in json.loads(frozen):
        observed = observe(ref, row)
        group = counts.setdefault(str(row['gap']), Counter())
        group['total'] += 1
        group['state'] += observed['tag'] == '3FFF' and int(observed['sw'], 16) & 0x383f == 0x3820
        for kind, predicted in row['predicted'].items():
            group[kind] += observed['result'] == predicted
        results.append(dict(row, **observed))
    assert source_hashes(paths) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-fpatan-pc53-correction-v1', native_capture=False,
                  sources_sha256=hashes, plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'], counts=counts, results=results)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(len(results), counts, flush=True)


if __name__ == '__main__':
    main()
