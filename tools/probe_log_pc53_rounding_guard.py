# SPDX-License-Identifier: GPL-3.0-or-later
"""Challenge reduced-precision general-logarithm admission near rounding boundaries."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import log2_bounds
from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from tangent_seed_reference import encode

J = 1 << 63
RADII = (55, 56, 57, 58, 59, 60, 61, 62)


def arguments(rng):
    for exponent, family in ((-15300, 'large-exponent'), (-1024, 'large-exponent'),
                             (-13, 'ordinary'), (-1, 'near-one'), (0, 'near-one'),
                             (19, 'ordinary'), (8191, 'large-exponent')):
        for tail in (1, 0x3504f333f9de6484 - 1, 0x3504f333f9de6484 + 1,
                     J - 1, rng.randrange(1, J)):
            yield 'fyl2x', family, normal(exponent, tail)
    for exponent, family in ((-62, 'small-offset'), (-37, 'small-offset'),
                             (-22, 'small-offset'), (-15, 'ordinary'),
                             (-9, 'ordinary'), (-3, 'ordinary'), (-2, 'near-limit')):
        last = 0x15f619980c4336f7 if exponent == -2 else J - 1
        for tail, sign in product((1, last, rng.randrange(2, last)), range(2)):
            yield 'fyl2xp1', family, normal(exponent, tail, sign)


def model(operation, x, sig_y, exponent_y, sign_y, rc):
    offset = operation == 'fyl2xp1'
    lo, hi = log2_bounds(decode_extended(x), offset=offset)
    direction = magnitude_rc(int((hi < 0) != bool(sign_y)), rc)
    a, b = sorted((abs(lo), abs(hi)))
    scale = sig_y * Fraction(2) ** (exponent_y - 63)
    sign = int((hi < 0) != bool(sign_y)) << 79
    lower, upper = a * scale, b * scale
    exact = sign | encode(lower, 2, direction)
    assert exact == sign | encode(upper, 2, direction)
    stable = []
    for bits in RADII:
        radius = upper / (1 << bits)
        stable.append(encode(lower - radius, 2, direction) == encode(upper + radius, 2, direction))
    return exact, stable


def plan():
    rng = Random(0x8087_109A)
    for operation, family, x in arguments(rng):
        lower, upper = log2_bounds(decode_extended(x), offset=operation == 'fyl2xp1')
        coefficient = abs((lower + upper) / 2)
        probe_sig = rng.randrange(J + J//16, 2*J - J//16)
        quantum = Fraction(2) ** (exponent_of(coefficient * probe_sig) - 63)
        centered = (coefficient * probe_sig) // (2048 * quantum) * 2048
        for rc in range(4):
            edge = int((centered + (1024 if rc == 0 else 0)) * quantum / coefficient)
            for index, sig in enumerate((edge - 129, edge - 1, edge, edge + 1,
                                         edge + 129, rng.randrange(J, 2 * J))):
                assert J <= sig < 2 * J
                y_exp = (-83, 0, 113)[index % 3]
                for sign in range(2):
                    y = normal(y_exp, sig - J, sign)
                    want, stable = model(operation, x, sig, y_exp, sign, rc)
                    yield dict(operation=operation, family=family, x=f'{x:020X}', y=f'{y:020X}',
                               rc=rc, control=f'{0x2ff | rc << 10:04X}', stress=index != 5,
                               math=f'{want:020X}', stable=stable)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    files = (*SOURCE_FILES, 'tools/probe_log_pc53_rounding_guard.py', 'tools/probe_fyl2xp1_unit_factor.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    reference = load_reference(start=0x60110, segment_gap=112)
    totals = Counter()
    groups = {}
    results = []
    for index, row in enumerate(json.loads(frozen), 1):
        obs = observe(reference, row)
        word_match = obs['result'] == row['math']
        state_match = obs['tag'] == '3FFF' and int(obs['sw'], 16) & 0x383f == 0x3820
        group = groups.setdefault(row['operation'] + '/' + row['family'], Counter())
        for counts in (totals, group):
            counts['observations'] += 1
            counts['math-mismatch'] += not word_match
            counts['state-mismatch'] += not state_match
            for bits, stable in zip(RADII, row['stable']):
                counts[f'stable-{bits}'] += stable
                counts[f'stable-mismatch-{bits}'] += stable and not (word_match and state_match)
        results.append(dict(row, **obs))
        if index % 1024 == 0:
            print(index, flush=True)
    assert source_hashes(files) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-log-pc53-rounding-guard-v1', native_capture=False,
                  sources_sha256=hashes, plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=reference[1]['derived_image_sha256'],
                  radii=RADII, totals=totals, groups=groups, results=results)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(dict(totals), flush=True)


if __name__ == '__main__':
    main()
