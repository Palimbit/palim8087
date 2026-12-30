# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast a fixed-position scale transfer with a normalized 67-bit chop."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J
from probe_log_preproduct_neighbors import COARSE, WITNESSES, holdout, measure, scale_candidates, scale_constant


def chop(value, fractional_bits):
    return Fraction(int(value * (1 << fractional_bits)), 1 << fractional_bits)


def compare(row, constant):
    x = int(row['x'], 16)
    coefficient = Fraction(row['coefficient'])
    k, _ = scale_candidates(coefficient, constant)
    scaled = Fraction(k, COARSE) * constant
    normalized = chop(scaled, 66 - exponent_of(scaled))
    fixed = chop(scaled, 65)
    return dict(x=row['x'], coefficient=str(coefficient), coarse=k,
                normalized_67=str(normalized), fixed_q65=str(fixed),
                normalized_matches=normalized == coefficient, fixed_matches=fixed == coefficient,
                below_two=coefficient < 2, positive=x >> 79 == 0,
                distance_from_unit=(x & (2 * J - 1)) - J)


def summarize(rows):
    return dict(subjects=len(rows),
                normalized_67=sum(row['normalized_matches'] for row in rows),
                fixed_q65=sum(row['fixed_matches'] for row in rows),
                distinguished=sum(row['normalized_matches'] != row['fixed_matches'] for row in rows),
                neither=sum(not (row['normalized_matches'] or row['fixed_matches']) for row in rows),
                exceptions=[row for row in rows if not row['fixed_matches']])


def focused_subjects(constant):
    # C = 2 is within a few mantissa ulps of the rational order-two threshold.
    # The outer points bracket it after the earlier product's quantization.
    for exponent, negative in product((-59, -45, -32), (False, True)):
        root = 6 / constant
        delta = Fraction(-1 if negative else 1, 1 << -exponent)
        for _ in range(3):
            root = 6 / constant / (1 - root * delta / 2 + (root * delta)**2 / 3)
        midpoint = round(root * J)
        for distance in (-512, -96, 96, 512):
            yield exponent, Fraction(midpoint + distance, J), negative, 'scaled-product-binade'
    for exponent, distance in product((-57, -55, -32), (2, 4, 16, 32, 64, 128)):
        yield exponent, Fraction(J + distance, J), False, 'positive-significand-one'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    raw = args.capture.read_bytes()
    capture = json.loads(raw)
    assert not capture['native_capture']
    assert source_hashes(capture['sources_sha256']) == capture['sources_sha256']
    hashes = source_hashes((*capture['sources_sha256'], 'tools/analyze_log_scale_transfer.py'))
    constant = scale_constant()
    archive = [compare(row, constant) for record in capture['archive'].values() for row in record['subjects']]
    neighbors = [compare(row, constant) for row in capture['subjects']]
    for witness in WITNESSES:
        matching = [row for row in neighbors if int(row['x'], 16) == witness]
        assert len(matching) == 1 and matching[0]['fixed_matches'] and not matching[0]['normalized_matches']

    reference = load_reference(start=0x62800, segment_gap=144)
    replay = load_reference(start=0x65000, segment_gap=160)
    rng = Random(0x8087_6532)
    focused, training, held = [], [], []
    for exponent, magnitude, negative, group in focused_subjects(constant):
        offset, x, alternate = operands(exponent, magnitude, negative)
        coefficient = measure(reference, x, offset, exponent, rng, training)
        holdout(replay, x, alternate, exponent, coefficient, rng, held)
        focused.append(dict(compare(dict(x=f'{x:020X}', coefficient=str(coefficient)), constant), group=group))
    assert source_hashes(hashes) == hashes
    by_group = {group: summarize([row for row in focused if row['group'] == group])
                for group in sorted({row['group'] for row in focused})}
    results = dict(archive=summarize(archive), neighbors=summarize(neighbors), **by_group)
    report = dict(schema='palim8087-log-scale-transfer-v1', native_capture=False,
                  sources_sha256=hashes, capture_sha256=sha256(raw).hexdigest(),
                  linked_images_sha256=[image[1]['derived_image_sha256'] for image in (reference, replay)],
                  scale_constant=str(constant), summary=results,
                  archive=archive, neighbors=neighbors, focused=focused, training=training, holdout=held)
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    for name, summary in results.items():
        print(name, {key: value for key, value in summary.items() if key != 'exceptions'}, flush=True)
    print('observations', len(training), len(held), flush=True)


if __name__ == '__main__':
    main()
