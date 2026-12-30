# SPDX-License-Identifier: GPL-3.0-or-later
"""Check fixed reconstruction hypotheses against known and held-out E8087 responses."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from build_storage import is_build_output
from check_f2xm1_division_order import quotient
from check_f2xm1_factor_transfers import SCALE, integer, quant, packet
from probe_f2xm1_neighborhood import BASELINE, ROOT, canonical_json, source_hashes

from f2xm1_reference import ideal, rank
from f2xm1_reconstruction_words_reference import quantize, reduction
from f2xm1_short_product_reference import denominator, evaluate

ONE = 1 << SCALE
# Freeze these profiles before reading the independent responses.
PROFILES = {
    'q66-floor': (66, 'floor', 67, 'odd'),
    'q67-nearest': (67, 'nearest', 67, 'odd'),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_observations(path):
    obj = json.loads(path.read_bytes())
    assert obj['passed'] and not obj['native_capture']
    assert source_hashes(obj['source_git_lf_sha256']) == obj['source_git_lf_sha256']
    return obj


def transfer_profile(numerator, divisor, decisions, profile):
    """Use an early quotient, then separately transfer 1+y before each shift."""
    q_bits, q_mode, y_bits, y_mode = profile
    value = quotient(numerator, divisor, q_bits, q_mode)
    rational = quantize(Fraction(numerator, divisor), q_bits, q_mode)
    assert value == integer(rational)
    checks = 1
    for index in reversed(decisions):
        transferred = quant(ONE + value, 67, 'floor')
        updated = value + (transferred >> index)
        value = quant(updated, y_bits, y_mode)

        unit = Fraction(1, 1 << 66)
        term = ((1 + rational) // unit) * unit
        # 0 <= y <= 0.5 implies the exponent of 1+y is always zero.
        assert 1 <= 1 + rational < 2 and integer(term) == transferred
        rational += term / (1 << index)
        unit = Fraction(2) ** (rational.numerator.bit_length()
                              - rational.denominator.bit_length() - y_bits)
        if rational >= unit * (1 << y_bits):
            unit *= 2
        magnitude, tail = divmod(rational, unit)
        assert (1 << (y_bits - 1)) <= magnitude < (1 << y_bits)
        assert y_mode == 'odd'
        rational = (int(magnitude) | int(bool(tail))) * unit
        assert value == integer(rational)
        checks += 2
    result = packet(value, ONE)
    assert result == f'{packet_fraction(rational):020X}'
    return result, checks + 1


def packet_fraction(value):
    from f2xm1_reference import pack_positive
    # Both computation paths are exact dyadic by construction.
    n, d = value.as_integer_ratio()
    assert not (d & (d - 1))
    return pack_positive(n, 1 - d.bit_length())


def score(rows):
    pairs = Counter()
    correction = {}
    checks = 0
    for angle, expected in rows:
        raw = int(angle, 16)
        base = evaluate(raw)['result']
        residual, decisions = reduction(raw)
        rounded = quantize(residual, 64, 'nearest')
        n, d = integer(rounded), integer(denominator(rounded))
        pairs['baseline', base == expected, base == expected] += 1
        for name, profile in PROFILES.items():
            actual, count = transfer_profile(n, d, decisions, profile) if decisions else (base, 0)
            checks += count
            pairs[name, actual == expected, base == expected] += 1
            if actual != base:
                correction.setdefault(name, []).append(dict(angle=angle, expected=expected,
                                                            baseline=base, profile=actual))
    return dict(
        cases=len(rows), rational_checks=checks,
        matches={name: sum(pairs[name, True, original] for original in (True, False))
                 for name in ['baseline', *PROFILES]},
        corrected={name: pairs[name, True, False] for name in PROFILES},
        regressions={name: pairs[name, False, True] for name in PROFILES},
        changed=correction)


def thresholds(obj):
    plan = obj['plan']
    by_angle = {int(row['angle'], 16): row for row in plan['requests']}
    results = {int(raw, 16): row for raw, row in obj['results'].items()}
    observations = []
    order_inversions = 0
    upward_error = 0
    outside_floor_nearest = 0
    for angle, result in results.items():
        actual = rank(int(result['result'], 16))
        nearest = rank(int(by_angle[angle]['nearest'], 16))
        floor = rank(ideal(angle, 3))
        upward_error += actual > nearest
        outside_floor_nearest += not floor <= actual <= nearest
    for center in plan['centers']:
        raw = center['center']
        radius = plan['radius']
        steps = list(range(raw - radius + 1, raw + radius + 1))
        counts = {x: results[x]['guest_f2xm1_instruction_count']
                     - results[x-1]['guest_f2xm1_instruction_count'] for x in steps}
        order_inversions += sum(rank(int(results[x-1]['result'], 16))
                                > rank(int(results[x]['result'], 16)) for x in steps)
        if center['kind'] != 'threshold':
            continue
        predicted = [x for x in steps if by_angle[x-1]['decisions'] != by_angle[x]['decisions']]
        assert len(predicted) == 1, center
        strongest, second = sorted(counts, key=lambda x: -abs(counts[x]))[:2]
        observations.append(dict(path=center['path'], center=f'{raw:020X}',
                                 reducer_boundary=f'{predicted[0]:020X}', largest_change=f'{strongest:020X}',
                                 largest_change_instructions=counts[strongest], second_change_instructions=counts[second],
                                 strong_alignment=strongest == predicted[0] and abs(counts[strongest]) >= 100
                                 and abs(counts[second]) < 100))
    return dict(
        intervals=len(plan['centers']), observations=observations, order_inversions=order_inversions,
        strong_boundary_alignments=sum(row['strong_alignment'] for row in observations),
        results_above_nearest=upward_error, results_outside_math_floor_nearest=outside_floor_nearest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--holdout', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output directory under build required')
    output.mkdir(parents=True)
    profile_config = canonical_json(PROFILES)
    (output / 'profiles.json').write_bytes(profile_config)
    profile_hash = hashlib.sha256(profile_config).hexdigest()
    capture = load_observations(args.capture)
    assert capture['baseline_sha256'] == digest(ROOT / BASELINE)
    assert capture['plan_sha256'] == hashlib.sha256(canonical_json(capture['plan'])).hexdigest()
    assert capture['alternate_results'] == {angle: capture['results'][angle]
                                            for angle in capture['plan']['repeat_angles']}
    groups = {True: [], False: []}
    for row in capture['plan']['requests']:
        angle = row['angle']
        groups[row['previous'] is not None].append((angle, capture['results'][angle]['result']))
    scores = dict(previous=score(groups[True]), adjacent=score(groups[False]))
    assert scores['previous']['matches']['baseline'] == 419
    assert scores['adjacent']['matches']['baseline'] == 522

    holdout = load_observations(args.holdout)
    assert holdout['calibration_capture_sha256'] == digest(args.capture)
    assert not set(holdout['results']).intersection(capture['results'])
    assert holdout['linked_image_sha256'] == capture['alternate_linked_image_sha256']
    scores['holdout'] = score([(angle, row['result']) for angle, row in holdout['results'].items()])
    assert (output/'profiles.json').read_bytes() == profile_config

    observed = thresholds(capture)
    assert observed['strong_boundary_alignments'] == 28
    assert observed['order_inversions'] == observed['results_outside_math_floor_nearest'] == 0
    sources = source_hashes([*capture['source_git_lf_sha256'],
                             'tools/check_f2xm1_division_order.py',
                             'tools/check_f2xm1_factor_transfers.py',
                             'tools/check_f2xm1_neighborhood.py'])
    result = dict(schema='palim8087-f2xm1-neighborhood-analysis-v1', passed=True,
                  baseline_sha256=digest(ROOT / BASELINE), capture_sha256=digest(args.capture),
                  holdout_sha256=digest(args.holdout), profiles_sha256=profile_hash, profiles=PROFILES,
                  source_git_lf_sha256=sources, thresholds=observed, scores=scores,
                  native_capture=False, numeric_rtl_enabled=False)
    (output/'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='ascii', newline='\n')
    print(json.dumps({group: {key: value for key, value in report.items() if key != 'changed'}
                      for group, report in scores.items()}))


if __name__ == '__main__':
    main()
