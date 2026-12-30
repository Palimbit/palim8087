# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate rounding controls at the second logarithm quotient."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import ceil, floor
from pathlib import Path
from random import Random

from analyze_log_scale_transfer import chop
from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_coarse_producer import negative_coarse
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_preproduct_neighbors import scale_constant
from probe_log_reciprocal_producer import CANDIDATE, denominator
from probe_log_signed_holdout import make_row, normal_state
from tangent_seed_reference import encode

CONTROLS = ('series',) + tuple((bits, mode) for bits, mode in product((65, 66, 67, 68), ('up', 'odd')))
PROFILE = (66, 'up')


def reduced(delta):
    exponent = exponent_of(abs(delta))
    magnitude = abs(delta) / Fraction(2) ** exponent
    if delta > 0:
        magnitude = chop(magnitude / denominator(delta, CANDIDATE), 58)
    shift = exponent_of(magnitude)
    return exponent, shift, magnitude / Fraction(2) ** shift


def scale(exponent, shift, magnitude, constant, control):
    if control == 'series':
        p = negative_coarse(exponent + shift, magnitude)
    else:
        bits, mode = control
        a = magnitude * Fraction(2) ** (exponent + shift)
        units = (1 - a / 2 - a * a / 12) * (1 << bits)
        rounded = ceil(units) if mode == 'up' else floor(units) | int(units.denominator != 1)
        p = chop(magnitude * (1 << bits) / (3 * rounded), 59)
    return chop(p * constant, 65) * Fraction(2) ** shift


def profile_name(control):
    return control if isinstance(control, str) else f'{control[0]}-{control[1]}'


def boundary_arguments(rng, constant):
    counts = Counter()
    seen = set()
    for exponent in (-57, -66, -37, -54, -32, -62, -49, -40):
        h = Fraction(2) ** exponent
        for _ in range(256):
            q = rng.randrange((1 << 59) // 3 + 128, (1 << 60) // 3 - 128)
            target = 3 * Fraction(q, 1 << 59)
            root = target
            for _ in range(3):
                a = root * h
                root = target * (1 - a / 2 - a * a / 12)
            # Try both raw representations of the same neighborhood. A
            # positive offset undergoes the earlier Q58 reciprocal chop.
            for negative in (False, True):
                positions = (root * J,) if negative else tuple(
                    (reduced_m / (1 - h * reduced_m)) * J
                    for reduced_m in (Fraction(floor(root * (1 << 58)) * 2 + 1, 1 << 59),
                                      Fraction(ceil(root * (1 << 58)) * 2 + 1, 1 << 59)))
                for sig in {b for pos in positions for b in (floor(pos), ceil(pos))}:
                    if not J <= sig < 2 * J or (exponent, sig, negative) in seen:
                        continue
                    m = Fraction(sig, J)
                    delta = (-1 if negative else 1) * m * h
                    amounts = reduced(delta)
                    expected = scale(*amounts, constant, PROFILE)
                    separates = [c for c in CONTROLS if counts[c, negative] < 8
                                 and scale(*amounts, constant, c) != expected]
                    if separates:
                        counts.update((c, negative) for c in separates)
                        seen.add((exponent, sig, negative))
                        yield exponent, m, negative, 'new-quotient-boundary'
            if len(counts) == 2 * (len(CONTROLS) - 1) and min(counts.values()) == 8:
                return


def predict(scale_value, exponent, y, rc, negative):
    sign = (y >> 79) ^ negative
    value = scale_value * abs(decode_extended(y)) * Fraction(2) ** exponent
    return (sign << 79) | encode(value, 2, magnitude_rc(sign, rc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--holdout', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    raw = args.holdout.read_bytes()
    holdout = json.loads(raw)
    assert not holdout['native_capture']
    assert source_hashes(holdout['sources_sha256']) == holdout['sources_sha256']
    hashes = source_hashes((*holdout['sources_sha256'], 'tools/probe_log_quotient_boundaries.py'))
    constant = scale_constant()
    rng = Random(0x8087_5966)
    plan = list(boundary_arguments(rng, constant))
    for raw_x in holdout['failing_subjects']:
        delta = decode_extended(int(raw_x, 16))
        e = exponent_of(delta)
        plan.append((e, delta / Fraction(2) ** e, False, 'replay-coarse-witness'))

    requests = []
    for exponent, magnitude, negative, group in plan:
        delta, x, alternate = operands(exponent, magnitude, negative)
        amounts = reduced(delta)
        options = {profile_name(c): scale(*amounts, constant, c) for c in CONTROLS}
        for rc, sign in product(range(4), (0, 1)):
            mode = magnitude_rc(sign ^ negative, rc)
            sig = next_multiplier(options[profile_name(PROFILE)], rng, mode)
            y = normal((-154, 173)[sign], sig - J + (-1, 1)[rc & 1], sign)
            predicted = {name: f'{predict(c, exponent, y, rc, negative):020X}' for name, c in options.items()}
            req = make_row('fyl2xp1', x, y, rc)
            match = make_row('fyl2x', alternate, y, rc) if alternate is not None else None
            requests.append(dict(request=req, equivalent=match, predicted=predicted, group=group))
    reference = load_reference(start=0x6e900, segment_gap=256)
    totals = {}
    results = []
    for row in requests:
        counts = totals.setdefault(row['group'], Counter())
        reply = observe(reference, row['request'])
        counts['cases'] += 1
        record = dict(row, observed=reply)
        for name, expected in row['predicted'].items():
            counts[name] += normal_state(reply) and reply['result'] == expected
        if row['equivalent'] is not None:
            alternate = observe(reference, row['equivalent'])
            counts['exact_pairs'] += 1
            counts['pair_differences'] += reply != alternate
            record['equivalent_observed'] = alternate
        results.append(record)
    assert source_hashes(hashes) == hashes
    summary = dict(schema='palim8087-log-quotient-boundaries-v1', native_capture=False,
                   sources_sha256=hashes, holdout_sha256=sha256(raw).hexdigest(),
                   linked_image_sha256=reference[1]['derived_image_sha256'],
                   chosen_control=PROFILE, totals=totals, results=results)
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(summary) + b'\n')
    print({group: dict(counts) for group, counts in totals.items()}, flush=True)


if __name__ == '__main__':
    main()
