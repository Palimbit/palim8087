# SPDX-License-Identifier: GPL-3.0-or-later
"""Predict the log coefficient through a normalized, truncated reciprocal reduction."""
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
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_coarse_producer import negative_coarse
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_preproduct_neighbors import WITNESSES, scale_constant
from probe_log_signed_holdout import make_row, normal_state
from tangent_seed_reference import encode


DENOMINATORS = ((None, 'exact'),) + tuple(product(range(64, 69), ('up', 'odd')))
CANDIDATE = (66, 'odd')


def denominator(offset, control):
    bits, mode = control
    value = 1 + offset
    if bits is None:
        return value
    units = value * (1 << bits)
    rounded = ceil(units) if mode == 'up' else floor(units) | int(units.denominator != 1)
    return Fraction(rounded, 1 << bits)


def coefficient(offset, constant, control=CANDIDATE, normalize_first=False):
    exponent = exponent_of(abs(offset))
    if offset < 0:
        relative = -offset / Fraction(2) ** exponent
    else:
        relative = offset / (Fraction(2) ** exponent * denominator(offset, control))
        if normalize_first:
            shift = exponent_of(relative)
            relative = chop(relative / Fraction(2) ** shift, 58) * Fraction(2) ** shift
        else:
            relative = chop(relative, 58)
    shift = exponent_of(relative)
    preproduct = negative_coarse(exponent + shift, relative / Fraction(2) ** shift)
    return chop(preproduct * constant, 65) * Fraction(2) ** shift, shift


def compare_captured(capture, constant):
    results = {}
    for group in ('archive', 'neighbors', 'focused'):
        counts = Counter()
        failures = []
        for row in capture[group]:
            x = decode_extended(int(row['x'], 16))
            observed = Fraction(row['coefficient'])
            predicted, shift = coefficient(x, constant)
            counts['subjects'] += 1
            counts['matches'] += predicted == observed
            counts['unchanged_exponent'] += shift == 0
            counts['unchanged_exponent_matches'] += shift == 0 and predicted == observed
            if predicted != observed:
                failures.append(dict(x=row['x'], predicted=str(predicted), observed=str(observed), shift=shift))
        results[group] = dict(counts=counts, failures=failures)
    return results


def subjects(rng, witness):
    for exponent in (-75, -69, -65, -63, -60, -59, -58, -57, -55, -52, -49, -45, -41, -37, -34, -32):
        for _ in range(5):
            yield exponent, Fraction(J + rng.getrandbits(63), J), 'general'
        if exponent >= -63:
            quantum = 1 << -exponent
            sig = (J + rng.getrandbits(63)) // quantum * quantum
            yield exponent, Fraction(sig, J), 'equivalent'
    for exponent in (-65, -59, -57, -55, -45, -32):
        edge = J * Fraction(2) ** exponent / (1 - Fraction(2) ** exponent)
        for bits in sorted({0, 16, 32, 64, max(0, int(edge) - 1), int(edge) + 1, int(edge) + 32}):
            yield exponent, Fraction(J + bits, J), 'near-one'
    yield -59, Fraction(witness & (2 * J - 1), J), 'archived-counterexample'


def denominator_boundaries(rng, constant, excluded):
    # For reciprocal m / (1 + m*2^e), solve the exact boundary Q / 2^58
    # for m. Check the raw significands straddling that rational.
    retained = Counter()
    controls = tuple(c for c in DENOMINATORS if c != CANDIDATE)
    for exponent in (-63, -59, -57, -54, -50, -46, -42, -38, -34, -32):
        scale = Fraction(2) ** exponent
        for attempt in range(500):
            q = (1 << 58) + attempt if attempt < 32 else rng.randrange(1 << 58, 1 << 59)
            edge = Fraction(q, (1 << 58) - q * scale)
            for sig in (floor(edge * J), ceil(edge * J)):
                if not J <= sig < 2 * J or (exponent, sig) in excluded:
                    continue
                m = Fraction(sig, J)
                offset = m * scale
                expected, _ = coefficient(offset, constant)
                useful = [control for control in controls
                          if retained[control] < 12 and coefficient(offset, constant, control)[0] != expected]
                if useful:
                    excluded.add((exponent, sig))
                    retained.update(useful)
                    yield exponent, m, 'denominator-boundary'
            if len(retained) == len(controls) and min(retained.values()) == 12:
                return


def predict(scale, exponent, y, rc):
    negative = y >> 79
    value = scale * abs(decode_extended(y)) * Fraction(2) ** exponent
    return (negative << 79) | encode(value, 2, magnitude_rc(negative, rc))


def alternatives(offset, constant):
    for bits, mode in DENOMINATORS:
        name = f'{bits}-{mode}' if bits is not None else mode
        yield name, coefficient(offset, constant, (bits, mode))[0]
    yield 'normalize-first-exact', coefficient(offset, constant, (None, 'exact'), normalize_first=True)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--transfer', required=True, type=Path)
    parser.add_argument('--previous', type=Path, help='exclude previously measured denominator boundaries')
    parser.add_argument('--seed', type=lambda value: int(value, 0), default=0x8087_E665)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    raw = args.transfer.read_bytes()
    capture = json.loads(raw)
    assert not capture['native_capture']
    assert source_hashes(capture['sources_sha256']) == capture['sources_sha256']
    sources = (*SOURCE_FILES, *capture['sources_sha256'], 'tools/probe_log_coarse_producer.py',
               'tools/probe_log_reciprocal_producer.py')
    hashes = source_hashes(sources)
    rng = Random(args.seed)
    previous_bytes = args.previous.read_bytes() if args.previous else None
    excluded = set()
    if previous_bytes is not None:
        previous = json.loads(previous_bytes)
        assert previous['schema'] == 'palim8087-log-reciprocal-producer-v1' and not previous['native_capture']
        for row in previous['results']:
            raw_x = int(row['request']['x'], 16)
            excluded.add((((raw_x >> 64) & 0x7fff) - 16383, raw_x & (2 * J - 1)))
    constant = scale_constant()
    archives = compare_captured(capture, constant)
    plan = []
    arguments = dict(((e, m), group) for e, m, group in subjects(rng, WITNESSES[0]))
    for e, m, group in denominator_boundaries(rng, constant, excluded):
        arguments.setdefault((e, m), group)
    for (exponent, magnitude), group in arguments.items():
        delta, x, alternate = operands(exponent, magnitude, False)
        scale, shift = coefficient(delta, constant)
        controls = dict(alternatives(delta, constant))
        for rc, negative_y in product(range(4), (False, True)):
            mode = magnitude_rc(negative_y, rc)
            edge = (-1, 1)[(rc + negative_y) % 2]
            y = normal(-117 if edge < 0 else 342, next_multiplier(scale, rng, mode) - J + edge, negative_y)
            predicted = predict(scale, exponent, y, rc)
            predictions = {name: f'{predict(c, exponent, y, rc):020X}' for name, c in controls.items()}
            plan.append(dict(request=make_row('fyl2xp1', x, y, rc),
                             equivalent=make_row('fyl2x', alternate, y, rc) if alternate is not None else None,
                             predicted=f'{predicted:020X}', predictions=predictions, coefficient=str(scale), shift=shift, group=group))
    reference = load_reference(start=0x68200, segment_gap=192)
    totals = {}
    rows = []
    control_scores = Counter()
    boundary_scores = Counter()
    failing_subjects = set()
    for entry in plan:
        key = 'unchanged_exponent' if entry['shift'] == 0 else 'shifted_exponent'
        counts = totals.setdefault(key, Counter())
        request, equivalent = entry['request'], entry['equivalent']
        result = observe(reference, request)
        matches = normal_state(result) and result['result'] == entry['predicted']
        for name, expected in entry['predictions'].items():
            control_match = normal_state(result) and expected == result['result']
            control_scores[name] += control_match
            if entry['group'] == 'denominator-boundary':
                boundary_scores[name] += control_match
        counts['fyl2xp1'] += 1
        counts['fyl2xp1_matches'] += matches
        if not matches:
            failing_subjects.add(request['x'])
        record = dict(entry, observed=result, matches=matches)
        if equivalent:
            second = observe(reference, equivalent)
            counts['fyl2x'] += 1
            counts['fyl2x_matches'] += normal_state(second) and second['result'] == entry['predicted']
            counts['equivalent_differences'] += second != result
            record['equivalent_observed'] = second
        rows.append(record)
    assert source_hashes(sources) == hashes
    report = dict(schema='palim8087-log-reciprocal-producer-v1', native_capture=False,
                  sources_sha256=hashes, transfer_sha256=sha256(raw).hexdigest(),
                  seed=args.seed, previous_sha256=sha256(previous_bytes).hexdigest() if previous_bytes else None,
                  totals=totals, results=rows, archived_coefficient_comparison=archives,
                  candidate_denominator=CANDIDATE, control_scores=control_scores, boundary_scores=boundary_scores,
                  denominator_boundary_observations=sum(r['group'] == 'denominator-boundary' for r in rows),
                  subjects=len({entry['request']['x'] for entry in plan}),
                  failing_subjects=sorted(failing_subjects),
                  linked_image_sha256=reference[1]['derived_image_sha256'])
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print({group: dict(counts) for group, counts in totals.items()}, flush=True)
    print('denominator boundaries', dict(boundary_scores), flush=True)
    print('archived', {group: result['counts'] for group, result in archives.items()}, flush=True)


if __name__ == '__main__':
    main()
