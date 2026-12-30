# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure effective log coefficients with adaptive PC53 multiply thresholds."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import log2_bounds
from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc, possible_coefficient

J = 1 << 63


def next_multiplier(midpoint, rng, rc):
    best = None
    for _ in range(64):
        estimate = rng.randrange(J + J//8, 2*J - J//8)
        unit = Fraction(2) ** (exponent_of(midpoint * estimate) - 63)
        units = midpoint * estimate // (2048 * unit) * 2048
        edge = (units + (1024 if rc == 0 else 0)) * unit
        sig = round(edge / midpoint)
        distance = abs(edge / sig - midpoint)
        if best is None or distance < best[0]:
            best = distance, sig
    return best[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    prior = args.capture.read_bytes()
    capture = json.loads(prior)
    assert not capture['native_capture'] and source_hashes(capture['sources_sha256']) == capture['sources_sha256']
    paths = (*SOURCE_FILES, 'tools/probe_log_intermediate_coefficient.py',
             'tools/probe_fyl2xp1_unit_factor.py', 'tools/probe_log_finite_reconstruction.py')
    hashes = source_hashes(paths)
    factors = sorted({(r['operation'], r['x']) for r in capture['results'] if r['result'] != r['math']})
    subjects = [factor for index, factor in enumerate(factors) if index % 4 == 1]
    subjects.extend(sorted({(r['operation'], r['x']) for r in capture['results']
                            if r['stable'][3] and r['result'] != r['math']} - set(subjects)))
    reference = load_reference(start=0x60240, segment_gap=128)
    rng = Random(0x8087_10D3)
    results, catalog = [], []
    totals = Counter()
    for op, x in subjects:
        value = decode_extended(int(x, 16))
        a, b = sorted(abs(v) for v in log2_bounds(value, offset=op == 'fyl2xp1'))
        nominal = (a + b) / 2
        unit = Fraction(2) ** (exponent_of(nominal) - 63)
        low, high = nominal - 512 * unit, nominal + 512 * unit
        for i in range(20):
            rc = i % 4
            sig = next_multiplier((low + high) / 2, rng, rc)
            y = normal((0, 81, -94)[i % 3], sig-J, (i//3)%2)
            row = dict(operation=op, x=x, y=f'{y:020X}', control=f'{0x2ff | rc << 10:04X}', rc=rc)
            obs = observe(reference, row)
            word = int(obs['result'], 16)
            assert obs['tag'] == '3FFF' and int(obs['sw'], 16) & 0x383f == 0x3820
            lo, hi = possible_coefficient(word, abs(decode_extended(y)), 2, magnitude_rc(word>>79, rc))
            low, high = max(low, lo), min(high, hi)
            results.append(dict(row, **obs))
            if low > high:
                break
        totals['arguments'] += 1
        totals['compatible'] += low <= high
        totals['math-inside'] += low <= nominal <= high
        totals['narrower-than-one-unit'] += low <= high and high - low < unit
        catalog.append(dict(operation=op, x=x, compatible=low<=high,
                            deviation_units=[float((low-nominal)/unit),float((high-nominal)/unit)],
                            low=str(low),high=str(high)))
    assert source_hashes(paths) == hashes
    report = dict(schema='palim8087-log-intermediate-coefficient-v1', native_capture=False,
                  source_capture_sha256=sha256(prior).hexdigest(), sources_sha256=hashes,
                  linked_image_sha256=reference[1]['derived_image_sha256'],
                  totals=totals, observations=len(results), subjects=catalog, results=results)
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(len(results), dict(totals), flush=True)


if __name__ == '__main__':
    main()
