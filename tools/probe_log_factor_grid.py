# SPDX-License-Identifier: GPL-3.0-or-later
"""Recover the pre-product grid of E8087 1.3 using truncating products."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_log_precision import near_boundary
from probe_log_rounding_order import coefficient_cell, intersection, round_grid
from probe_log_signed_holdout import normal_state

SEED = 0x80871567
J = 1 << 63


def subjects():
    rng = Random(SEED)
    for pc, n in ((3, 32), (2, 8), (0, 4)):
        for negative in (0, 1):
            for exponent in (-15, -14, -12, -8, -3):
                for i in range(n if exponent == -15 else n // 4):
                    yield pc, normal(exponent, rng.randrange(J), negative)


def carry_subjects():
    rng = Random(SEED + 2)
    for pc, n in ((3, 112), (2, 24), (0, 6)):
        for negative in (0, 1):
            for _ in range(n):
                yield pc, normal(-15, rng.randrange(J // 2, J), negative)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--carry', action='store_true')
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/probe_log_precision.py',
                            'tools/probe_log_rounding_order.py', 'tools/probe_log_factor_grid.py',
                            'tools/probe_log_signed_holdout.py'))
    out.mkdir(parents=True)
    plan = canonical_json(list(carry_subjects() if args.carry else subjects()))
    (out / 'plan.json').write_bytes(plan)
    rng = Random(SEED + (3 if args.carry else 1))
    ref = load_reference(start=0x75c00, segment_gap=192)
    results = []
    for pc, x in json.loads(plan):
        rows, cells = [], []
        for iteration in range(72):
            sig = J if not cells else near_boundary((lo + hi) / 2, rng, pc, 3)
            y = normal(0, sig - J)
            req = dict(operation='fyl2xp1', x=f'{x:020X}', y=f'{y:020X}', control=f'{0xcff | pc << 8:04X}')
            obs = observe(ref, req)
            assert normal_state(obs)
            rows.append(dict(req, **obs))
            cells.append(coefficient_cell(int(obs['result'], 16), y, pc, 3, None))
            cell = intersection(cells)
            assert cell
            lo, hi = round_grid(*cell, 67)
            if lo >= hi:
                break
        results.append(dict(pc=pc, x=f'{x:020X}', lower=str(lo), upper=str(hi), unique=lo == hi, rows=rows))
        if len(results) % 16 == 0:
            print(len(results), sum(r['unique'] for r in results), sum(len(r['rows']) for r in results), flush=True)
    assert source_hashes(hashes) == hashes and plan == (out / 'plan.json').read_bytes()
    report = dict(schema='palim8087-log-factor-grid-v1', native_capture=False, carry=args.carry, results=results,
                  plan_sha256=sha256(plan).hexdigest(), source_sha256=hashes,
                  linked_image_sha256=ref[1]['derived_image_sha256'])
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(len(results), sum(r['unique'] for r in results))


if __name__ == '__main__':
    main()
