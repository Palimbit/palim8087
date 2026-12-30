# SPDX-License-Identifier: GPL-3.0-or-later
"""Test the aligned quotient with archived results and an independent software replay."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from load_reference import decode_extended
from log_pc53_reference import admitted, quotient_fields, result
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_quotient_boundaries import boundary_arguments
from probe_log_preproduct_neighbors import scale_constant
from probe_log_signed_holdout import make_row, normal_state


def plan(rng, forbidden):
    samples = set()
    for exponent, negative in product((-78, -73, -67, -64, -63, -59, -58, -57, -55, -51,
                                       -47, -45, -39, -36, -33, -32), (False, True)):
        fractions = {0, 1, J - 1}
        fractions.update(rng.getrandbits(63) for _ in range(3))
        if exponent >= -63:
            alignment = 1 << (-exponent - negative)
            fractions.add(rng.randrange(J) // alignment * alignment)
        for raw in fractions:
            samples.add((exponent, Fraction(J + raw, J), negative))
    for exponent, magnitude, negative, _ in boundary_arguments(rng, scale_constant()):
        samples.add((exponent, magnitude, negative))
    for exponent, magnitude, negative in sorted(samples):
        offset, x, alternate = operands(exponent, magnitude, negative)
        if f'{x:020X}' in forbidden:
            continue
        reduced_exponent, *_, bits = quotient_fields(offset)
        coefficient = Fraction(bits, 1 << (65 + exponent - reduced_exponent))
        for rc in range(4):
            sign = (rc & 1) ^ negative
            mantissa = next_multiplier(coefficient, rng, magnitude_rc(sign ^ negative, rc))
            y = normal((-347, 127)[rc & 1], mantissa - J + (1 if rc < 2 else -1), sign)
            for name, raw_x in [('fyl2xp1', x)] + ([('fyl2x', alternate)] if alternate is not None else []):
                request = make_row(name, raw_x, y, rc)
                assert admitted(raw_x, y, name == 'fyl2xp1', int(request['control'], 16))
                yield request


def score(row):
    x, y, cw = (int(row[key], 16) for key in ('x', 'y', 'control'))
    expected = result(x, y, row['operation'] == 'fyl2xp1', cw)
    return f'{expected:020X}' if expected is not None else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', type=Path, required=True)
    parser.add_argument('--neighbors', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    files = (*SOURCE_FILES, 'tools/check_log_pc53_reference.py', 'verification/log_pc53_reference.py',
             'tools/probe_log_quotient_boundaries.py', 'tools/probe_log_second_quotient_neighbors.py')
    hashes = source_hashes(files)
    archived, receipts, subjects = [], {}, set()
    for path in [args.previous / name / 'result.json' for name in
                 ('coarse-producer', 'reciprocal-rounding', 'reciprocal-holdout', 'quotient-boundaries')] + [args.neighbors]:
        raw = path.read_bytes()
        capture = json.loads(raw)
        captured_sources = source_hashes(capture['sources_sha256'])
        if path.parent.name == 'reciprocal-rounding':
            recipe = (args.previous / 'upward-reciprocal-producer.py').read_bytes()
            captured_sources['tools/probe_log_reciprocal_producer.py'] = sha256(recipe.replace(b'\r\n', b'\n')).hexdigest()
        assert captured_sources == capture['sources_sha256']
        receipts[path.parent.name] = sha256(raw).hexdigest()
        if 'results' in capture:
            for row in capture['results']:
                archived.append(dict(row['request'], **row['observed']))
                if row.get('equivalent'):
                    archived.append(dict(row['equivalent'], **row['equivalent_observed']))
        else:
            archived.extend(capture['holdout'])
            for row in capture['subjects']:
                offset = decode_extended(int(row['x'], 16))
                exponent, *_, coefficient = quotient_fields(offset)
                assert Fraction(coefficient) * Fraction(2) ** (exponent - 65) == (
                    Fraction(row['coefficient']) * Fraction(2) ** (((int(row['x'], 16) >> 64) & 0x7fff) - 16383)), row
    totals = Counter()
    failures = []
    for row in archived:
        subjects.add(row['x'])
        expected = score(row)
        totals['archive_cases'] += expected is not None
        if expected is not None and (not normal_state(row) or expected != row['result']):
            failures.append(dict(row, predicted=expected, group='archive'))
    requests = [(request, score(request)) for request in plan(Random(0x8087_5866), subjects)]
    reference = load_reference(start=0x7a800, segment_gap=240)
    measured = []
    for req, expected in requests:
        obs = observe(reference, req)
        row = dict(req, **obs, predicted=expected)
        measured.append(row)
        totals[req['operation']] += 1
        if not normal_state(obs) or expected != obs['result']:
            failures.append(dict(row, group='holdout'))
    assert source_hashes(files) == hashes
    report = dict(schema='palim8087-log-pc53-aligned-quotient-v1', native_capture=False,
                  sources_sha256=hashes, inputs_sha256=receipts,
                  linked_image_sha256=reference[1]['derived_image_sha256'],
                  totals=totals, failures=failures, archived=archived, holdout=measured)
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(dict(totals), 'failures', len(failures), failures[:4], flush=True)
    assert not failures


if __name__ == '__main__':
    main()
