# SPDX-License-Identifier: GPL-3.0-or-later
"""Score finite arithmetic in logarithm reduction and reconstruction."""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from binary_transcendental_reference import log2_bounds
from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from log_factor_reference import evaluate, factors, inverse_ln2
from probe_f2xm1_neighborhood import ROOT, canonical_json, source_hashes
from tangent_seed_reference import encode


def magnitude_word(number, pc, rc):
    negative = number < 0
    direction = 3 - rc if negative and rc in (1, 2) else rc
    return (int(negative) << 79) | encode(abs(number), pc, direction)


def round_steps(width, policy):
    def apply(value, anchor=None):
        if not value:
            return value
        scale = Fraction(2) ** (width - 1 - (exponent_of(abs(value)) if anchor is None else anchor))
        scaled = abs(value) * scale
        floor, tail = divmod(scaled.numerator, scaled.denominator)
        if policy == 'nearest':
            floor += int(2 * tail > scaled.denominator or (2 * tail == scaled.denominator and floor & 1))
        elif policy == 'odd':
            floor |= bool(tail)
        return (-floor if value < 0 else floor) / scale
    return apply


def finite_log(value, width, policy, fixed_reduce, split_residual):
    quantize = round_steps(width, policy)
    power = exponent_of(value)
    normalized = value / Fraction(2)**power
    if normalized * normalized > 2:
        normalized /= 2
        power += 1
    inverted = normalized > 1
    deficit = quantize(1 - (1 / normalized if inverted else normalized), 0 if fixed_reduce else None)
    selected = []
    for index, logarithm in factors():
        shift = Fraction(1, 1 << index)
        trial = deficit - (1 - deficit) * shift
        if trial >= 0:
            deficit = quantize(trial, 0 if fixed_reduce else None)
            selected.append(quantize(logarithm))
    if split_residual:
        # The two rational forms are equal in exact arithmetic.
        ratio = quantize(deficit / (2 - deficit))
        square_over_three = quantize(quantize(ratio * ratio) / 3)
        residual = quantize(quantize(2 * ratio * inverse_ln2()) / (1 - square_over_three))
    else:
        residual = quantize(inverse_ln2() * deficit * (6 - 3 * deficit) /
                            (6 - 6 * deficit + deficit * deficit))
    for logarithm in reversed(selected):
        residual = quantize(residual + logarithm)
    return quantize(power + (residual if inverted else -residual))


@lru_cache(None)
def coefficients(op, word):
    value = decode_extended(word)
    shifted = value + 1 if op == 'fyl2xp1' else value
    lo, hi = log2_bounds(value, offset=op == 'fyl2xp1')
    models = {'math': (lo + hi) / 2, 'rational': evaluate(shifted)}
    for model in product((64, 67, 70), ('chop', 'odd', 'nearest'), (False, True), (False, True)):
        models['/'.join(map(str, model))] = finite_log(shifted, *model)
    return models


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--intervals', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    data = args.intervals.read_bytes()
    capture = json.loads(data)
    assert not capture['native_capture'] and source_hashes(capture['sources_sha256']) == capture['sources_sha256']
    paths = ['tools/probe_log_finite_reconstruction.py', 'verification/log_factor_reference.py',
             'verification/binary_transcendental_reference.py', 'verification/tangent_seed_reference.py']
    hashes = source_hashes(paths)
    words = {}
    counts = {}
    intervals = {}
    for row in capture['results']:
        op, pc, rc = (row[key] for key in ('operation', 'pc', 'rc'))
        x, y, expected = (int(row[key], 16) for key in ('x', 'y', 'result'))
        scores = words.setdefault(f'{op}/pc{pc}', Counter())
        counts[f'{op}/pc{pc}'] = counts.get(f'{op}/pc{pc}', 0) + 1
        multiplier = decode_extended(y)
        for name, value in coefficients(op, x).items():
            scores[name] += magnitude_word(multiplier * value, pc, rc) == expected
    for subject in capture['intervals']:
        op, raw = subject['operation'], int(subject['x'], 16)
        for pc, pair in zip((0, 2, 3), subject['intervals']):
            low, high = (Fraction(endpoint) for endpoint in pair)
            scores = intervals.setdefault(f'{op}/pc{pc}', Counter())
            for name, value in coefficients(op, raw).items():
                scores[name] += low <= abs(value) <= high
    assert source_hashes(paths) == hashes
    report = dict(schema='palim8087-log-finite-reconstruction-v1', native_capture=False,
                  input_sha256=sha256(data).hexdigest(), sources_sha256=hashes,
                  words=words, intervals=intervals, observations=counts, arguments=capture['subjects'])
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    for name, scores in words.items():
        print(name, counts[name], 'best', scores.most_common(3), 'math', scores['math'], flush=True)


if __name__ == '__main__':
    main()
