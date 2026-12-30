# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure log scale boundaries with adjacent X words and independent Y probes."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import ceil
from pathlib import Path
from random import Random

from binary_transcendental_reference import log2_bounds
from build_storage import is_build_output
from f2xm1_reference import ln2_words
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_rounding_order import coefficient_cell, intersection, inverse, round_grid
from probe_log_signed_holdout import make_row, normal_state, precision64
from tangent_seed_reference import encode

WITNESSES = (0x3FC4949E35A12AB81EE3, 0xBFD28D88756578C7AB5C)
COARSE = 1 << 60
FINE = 1 << 69


def scale_constant():
    lo, hi = ln2_words()
    return precision64(3 * Fraction(1 << 193, lo + hi))


def preproduct_cell(coefficient, constant):
    lo, hi, _, _ = inverse(coefficient, 67, 'down')
    return lo / constant, hi / constant


def scale_candidates(coefficient, constant):
    lo, hi = preproduct_cell(coefficient, constant)
    coarse = round((lo + hi) * COARSE / 2)
    candidates = range(ceil(lo * FINE), ceil(hi * FINE))
    return coarse, [candidate - coarse * (FINE // COARSE) for candidate in candidates]


def measure(reference, x, offset, exponent, rng, training):
    lo, hi = sorted(abs(bound) for bound in log2_bounds(offset, offset=True))
    scale = 1 << -exponent
    estimate = (lo + hi) * scale / 2
    step = Fraction(2) ** (exponent_of(estimate) - 63)
    cells = [(estimate - 1024 * step, estimate + 1024 * step, True, True)]
    for index in range(24):
        current = intersection(cells)
        assert current is not None, f'{x:020X}: inconsistent observations'
        rc = index % 4
        sign = (index // 4) % 2
        sig = next_multiplier((current[0] + current[1]) / 2, rng, magnitude_rc(sign ^ (offset < 0), rc))
        y = normal((-7, 0, 31)[index % 3], sig - J, sign)
        row = make_row('fyl2xp1', x, y, rc)
        obs = observe(reference, row)
        assert normal_state(obs)
        a, b, include_a, include_b = coefficient_cell(int(obs['result'], 16), y, 2, rc, None)
        cells.append((a * scale, b * scale, include_a, include_b))
        training.append(dict(row, **obs))
    current = intersection(cells)
    assert current is not None
    a, b = round_grid(*current, 67)
    assert a == b, f'{x:020X}: ambiguous 67-bit coefficient'
    return a


def holdout(reference, x, alternate, exponent, coefficient, rng, held):
    matches = pairs = 0
    for rc, sign, side in product(range(4), (0, 1), (-1, 1)):
        expected_sign = sign ^ (x >> 79)
        effective_rc = magnitude_rc(expected_sign, rc)
        sig = next_multiplier(coefficient, rng, effective_rc) + side
        y = normal(-173 if side < 0 else 231, sig - J, sign)
        magnitude = coefficient * abs(decode_extended(y)) * Fraction(2) ** exponent
        predicted = (expected_sign << 79) | encode(magnitude, 2, effective_rc)
        request = make_row('fyl2xp1', x, y, rc)
        record = observe(reference, request)
        assert normal_state(record)
        assert int(record['result'], 16) == predicted, request
        held.append(dict(request, **record))
        matches += 1
        if alternate is not None:
            request = make_row('fyl2x', alternate, y, rc)
            equivalent = observe(reference, request)
            assert equivalent == record, request
            held.append(dict(request, **equivalent))
            matches += 1
            pairs += 1
    return matches, pairs


def planned_subjects():
    for witness in WITNESSES:
        magnitude = witness & ((1 << 64) - 1)
        exponent = ((witness >> 64) & 0x7fff) - 16383
        for negative in (False, True):
            quantum = 1 << (-exponent - negative)
            aligned = (magnitude // quantum) * quantum
            plan = {
                magnitude + distance: 'same-word-neighborhood'
                for distance in (-256, -64, -32, -4, -2, -1, 0, 1, 2, 4, 32, 64, 256)
            }
            for anchor in (aligned, aligned + quantum):
                for distance in (-1, 0, 1):
                    plan[anchor + distance] = 'exact-one-plus-offset-neighborhood'
            for significand, group in sorted(plan.items()):
                yield exponent, Fraction(significand, J), negative, group


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', nargs=2, required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    sources = (*SOURCE_FILES,
               'tools/probe_log_preproduct_neighbors.py', 'tools/probe_log_signed_holdout.py',
               'tools/probe_log_rounding_order.py', 'tools/probe_log_exponent58.py',
               'tools/probe_log_intermediate_coefficient.py', 'tools/probe_fyl2xp1_unit_factor.py',
               'tools/probe_log_coefficient_holdout.py')
    hashes = source_hashes(sources)
    constant = scale_constant()
    archives = {}
    for path in args.archive:
        raw = path.read_bytes()
        capture = json.loads(raw)
        assert not capture['native_capture']
        assert source_hashes(capture['sources_sha256']) == capture['sources_sha256']
        archives[path.parent.name] = dict(
            sha256=sha256(raw).hexdigest(),
            subjects=[dict(x=row['x'], coefficient=row['coefficient']) for row in capture['subjects']],
        )
    reference = load_reference(start=0x62600, segment_gap=112)
    replay = load_reference(start=0x64c00, segment_gap=176)
    rng = Random(0x8087_6967)
    totals = Counter()
    subjects, training, held = [], [], []
    for exponent, magnitude, negative, group in planned_subjects():
        offset, x, alternate = operands(exponent, magnitude, negative)
        coefficient = measure(reference, x, offset, exponent, rng, training)
        coarse, corrections = scale_candidates(coefficient, constant)
        matches, pairs = holdout(replay, x, alternate, exponent, coefficient, rng, held)
        totals['subjects'] += 1
        totals['holdout_matches'] += matches
        totals['equivalent_pairs'] += pairs
        totals['requires_correction'] += 0 not in corrections
        totals['misses_three_offset_lattice'] += not ({0, -1, -2} & set(corrections))
        subjects.append(dict(x=f'{x:020X}', group=group, coefficient=str(coefficient),
                             coarse=coarse, corrections_q69=corrections,
                             fyl2x=f'{alternate:020X}' if alternate is not None else None))
        if totals['subjects'] % 12 == 0:
            print(dict(totals), flush=True)

    new_coefficients = {int(row['x'], 16): row['coefficient'] for row in subjects}
    for archive in archives.values():
        for row in archive['subjects']:
            raw_x = int(row['x'], 16)
            if raw_x in new_coefficients:
                assert new_coefficients[raw_x] == row['coefficient'], row
                totals['archived_replays'] += 1
            coarse, corrections = scale_candidates(Fraction(row['coefficient']), constant)
            row.update(coarse=coarse, corrections_q69=corrections)
    totals['training_observations'] = len(training)
    assert source_hashes(sources) == hashes
    report = dict(schema='palim8087-log-preproduct-neighbors-v1', native_capture=False,
                  sources_sha256=hashes, archive=archives, totals=totals,
                  linked_images_sha256=[image[1]['derived_image_sha256'] for image in (reference, replay)],
                  scale_constant=str(constant), subjects=subjects, training=training, holdout=held)
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(dict(totals), flush=True)


if __name__ == '__main__':
    main()
