# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay exact PC53 boundaries at adjacent arguments in linked E8087 1.3."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import bounds
from build_storage import is_build_output
from fyl2x_near_power_ties_reference import J, boundary
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from tangent_seed_reference import encode


def plan():
    rng = Random(0x8087_11A5E)
    for power, below, sy, rc in product(
        (-16381, -8192, -1025, -257, -63, -32, 32, 63, 257, 1025, 8192, 16382),
        (False, True), range(2), range(4),
    ):
        magnitude = abs(power)
        even_shift = (magnitude & -magnitude).bit_length() - 1
        target = 1024 if rc == 0 else 0
        for normalization in (magnitude.bit_length() - 1, magnitude.bit_length()):
            shift = normalization - even_shift
            period = 1 << (11 + shift)
            residue = (target << shift) * pow(magnitude >> even_shift, -1, period) % period
            candidates = [J + (rng.randrange(J) // period) * period + residue for _ in range(8)]
            if residue == 0:
                candidates.insert(0, J)
            chosen = [s for s in candidates if (s * magnitude).bit_length() == 64 + normalization]
            for index, sig in enumerate(chosen[:4]):
                x = normal(power - below, J - 1 - rng.randrange(8) if below else 1 + rng.randrange(8))
                y_exp = (-16382, -4000, 16383 - normalization, 791)[index]
                y = normal(y_exp, sig - J, sy)
                exact = boundary(x, y, rc)
                if exact is None:
                    continue
                lo, hi = bounds('fyl2x', x, y)
                base = power * decode_extended(y)
                assert lo <= hi and max(abs(lo - base), abs(hi - base)) * (1 << 64) < abs(base)
                negative = base < 0
                direction = 3 - rc if negative and rc in (1, 2) else rc
                for endpoint in (lo, hi):
                    assert ((int(negative) << 79) | encode(abs(endpoint), 2, direction)) == exact['word']
                yield dict(operation='fyl2x', x=f'{x:020X}', y=f'{y:020X}',
                           control=f'{0x2ff | rc << 10:04X}', rc=rc, power=power,
                           decreases=exact['decreases'], binade=exact['binade'],
                           expected=f"{exact['word']:020X}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    paths = (*SOURCE_FILES, 'tools/probe_fyl2x_near_power_ties.py',
             'verification/fyl2x_near_power_reference.py',
             'verification/fyl2x_near_power_ties_reference.py')
    hashes = source_hashes(paths)
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x60020, segment_gap=80)
    counts = Counter()
    results = []
    for row in json.loads(frozen):
        observed = observe(ref, row)
        agreed = (observed['result'] == row['expected'] and observed['tag'] == '3FFF'
                  and int(observed['sw'], 16) & 0x383f == 0x3820)
        counts['total'] += 1
        counts['binade' if row['binade'] else 'grid'] += 1
        counts['differences'] += not agreed
        results.append(dict(row, **observed, agrees=agreed))
    assert counts['binade'] and source_hashes(paths) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-fyl2x-pc53-exact-boundaries-v1', passed=not counts['differences'],
                  native_capture=False, sources_sha256=hashes, plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'], counts=counts, results=results)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(dict(counts), flush=True)


if __name__ == '__main__':
    main()
