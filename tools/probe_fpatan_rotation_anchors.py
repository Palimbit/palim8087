# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate arithmetic and reconstruction rules for general FPATAN."""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from probe_f2xm1_neighborhood import ROOT, canonical_json, source_hashes
from probe_fpatan_general_vectoring import J, angle
from tangent_seed_reference import encode


def quantize(value, power, rule):
    if not value:
        return value
    step = Fraction(2) ** power
    scaled = value / step
    integer, remainder = divmod(scaled.numerator, scaled.denominator)
    if rule == 'odd':
        integer |= int(remainder != 0)
    elif rule == 'nearest':
        twice = 2 * remainder
        integer += int(twice > scaled.denominator or (twice == scaled.denominator and integer & 1))
    return integer * step


@lru_cache(None)
def angles(width, rule):
    return tuple(quantize(angle(index), -index - width, rule) for index in range(1, 17))


def reconstruct(x, y, anchor, rule, width, accumulate, last):
    """Track two coordinates through selected shifts, then add angles in reverse."""
    selected = []
    for index in range(1, last + 1):
        unit = 1 << index
        x_power = (exponent_of(x) if anchor == 'split' else 1) - width + 1
        old_y = y
        y_power = (exponent_of(y) if y and anchor == 'split' else 1) - width + 1
        trial = y - quantize(x / unit, y_power, rule)
        if trial >= 0:
            x = quantize(x + quantize(old_y / unit, x_power, rule), x_power, rule)
            y = quantize(trial, y_power, rule)
            selected.append(index)
    q = y / x
    result = q / (1 + q*q/3)
    if accumulate and result:
        result = quantize(result, exponent_of(result) - width + 1, rule)
    constants = angles(width, rule)
    for index in reversed(selected):
        result += constants[index - 1]
        if accumulate:
            result = quantize(result, exponent_of(result) - width + 1, rule)
    return result, selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    raw = args.capture.read_bytes()
    capture = json.loads(raw)
    assert not capture['native_capture'] and source_hashes(capture['sources_sha256']) == capture['sources_sha256']

    models = list(product(('shared', 'split'), ('chop', 'odd', 'nearest'), (64, 67, 70), (False, True), (15, 16)))
    paths = ['tools/probe_fpatan_rotation_anchors.py', 'tools/probe_fpatan_general_vectoring.py',
             'verification/binary_transcendental_reference.py', 'verification/tangent_seed_reference.py']
    hashes = source_hashes(paths)
    groups = {}
    totals = Counter()
    cache = {}
    for row in capture['results']:
        raw_x, raw_y = (int(row[key], 16) for key in ('x', 'y'))
        gap, pc, rc = (row[key] for key in ('gap', 'pc', 'rc'))
        ranked = groups.setdefault(f'pc{pc}/gap{gap}', Counter())
        expected = int(row['result'], 16)
        sig_x, sig_y = (word & (2 * J - 1) for word in (raw_x, raw_y))
        key = sig_x, sig_y, gap
        if key not in cache:
            # Coordinates have one common power-of-two scale removed.
            x, y = Fraction(sig_x, J), Fraction(sig_y, J << gap)
            cache[key] = [reconstruct(x, y, *model) for model in models]
        for k, v in row['predicted'].items():
            matched = int(v, 16) == expected
            ranked[k] += matched
            totals[k] += matched
        for model, (value, rotations) in zip(models, cache[key]):
            if not value:
                continue
            name = '/'.join(map(str, model))
            for suffix, output in (('pc', encode(value, pc, rc)), ('internal64', encode(value, 3, 0))):
                matches = output == expected
                ranked[f'{name}/{suffix}'] += matches
                totals[f'{name}/{suffix}'] += matches
        ranked['total'] += 1
    assert source_hashes(paths) == hashes
    report = dict(schema='palim8087-fpatan-rotation-anchors-v1', native_capture=False,
                  observations=len(capture['results']), input_sha256=sha256(raw).hexdigest(),
                  sources_sha256=hashes, totals=totals, groups=groups)
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(len(capture['results']), totals.most_common(12), flush=True)


if __name__ == '__main__':
    main()
