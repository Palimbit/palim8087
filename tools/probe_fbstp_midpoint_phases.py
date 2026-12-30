# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe nonexact FBSTP midpoint phase pairs across quotient normalization."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from fbstp_fractional_reference import DECIMAL_MODULUS, packed_bcd
from load_reference import encode_normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fbstp_midpoints import CANONICALIZE, capture

PERIOD = 5**18


def plan():
    for exponent in range(52, 60):
        span = 1 << (exponent - 46)
        width = span // 32
        window = span * 64
        inverse = pow(2, exponent - 101, PERIOD)
        cells = {0, width//2, max(0, width-2), width-1}
        low = (1 << exponent) + 1
        high = min(1 << (exponent + 1), DECIMAL_MODULUS) - 1
        boundary = -(-DECIMAL_MODULUS // (1 << (59 - exponent)))
        for tail, prefix, phase in product(sorted(cells), (0, 1, 23), (Fraction(k, 16) for k in (1, 3, 5, 11, 15))):
            suffix = prefix * span + tail
            scaled = (suffix + phase) * PERIOD // window
            base = scaled * inverse % PERIOD
            first = base + -(-(low - base) // PERIOD) * PERIOD
            last = base + ((high - base) // PERIOD) * PERIOD
            assert first < last
            candidates = [first, last] if first < boundary <= last else [first]
            for n in candidates:
                q, r = divmod(n << 61, PERIOD)
                assert q % window == suffix and r != 0
                word = encode_normal(Fraction(2*n - 1, 2))
                assert word >> 64 == 16383 + exponent
                yield dict(exponent=exponent, n=n, angle=f'{word:020X}', control='03FF',
                           tail=tail, prefix=prefix, phase=str(phase), remainder=r,
                           ratio_exponent=exponent-60+int(n>=boundary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*CANONICALIZE, 'verification/fbstp_fractional_reference.py',
                            'tools/probe_fbstp_midpoint_phases.py'))
    requests = list(plan())
    frozen = canonical_json(requests)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75d00, segment_gap=192)
    results, aliases, cells = [], defaultdict(set), defaultdict(dict)
    counts = Counter()
    for row in requests:
        observed = capture(ref, row)
        assert observed['tag']=='FFFF' and int(observed['sw'], 16) & 0x383f == 0
        data = packed_bcd(int(row['angle'], 16))
        assert data is not None
        actual = observed['magnitude']
        assert actual in (row['n'] - 1, row['n'])
        bump = int(observed['bcd'], 16) != data
        assert not bump or actual==row['n']
        key = (row['exponent'], row['tail'], row['prefix'])
        aliases[(*key, row['phase'])].add(bump)
        cells[key][Fraction(row['phase'])] = bump
        counts['incremented' if bump else 'unchanged'] += 1
        results.append(dict(row, **observed, bump=bump))
    mixed = sum(len(set(group.values())) > 1 for group in cells.values())
    patterns = [[group[phase] for phase in sorted(group)] for group in cells.values()]
    nonmonotone = sum(sum(a != b for a, b in zip(pattern, pattern[1:])) > 1 for pattern in patterns)
    alias_differences = sum(len(group) > 1 for group in aliases.values())
    assert source_hashes(hashes) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-fbstp-midpoint-phases-v1', native_capture=False,
                  plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes,
                  linked_image_sha256=ref[1]['derived_image_sha256'], counts=counts,
                  mixed_phase_cells=mixed, nonmonotone_phase_cells=nonmonotone,
                  pairs_different_ratio_exponent=len(results)-len(aliases), alias_differences=alias_differences,
                  results=results)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(len(results), counts, 'phase changes', mixed, 'nonmonotone', nonmonotone,
          'ratio aliases', report['pairs_different_ratio_exponent'], alias_differences, flush=True)


if __name__ == '__main__':
    main()
