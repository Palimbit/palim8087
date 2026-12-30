# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the FYL2X coefficient across exponent changes of a fixed significand."""
import argparse
from hashlib import sha256
import json
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_log_factor_edge import J, LIMIT
from probe_log_precision import near_boundary
from probe_log_rounding_order import coefficient_cell, intersection, round_grid
from probe_log_signed_holdout import normal_state

SEED = 0x80872367


def subjects(seed, compact):
    rng = Random(seed)
    sigs = [LIMIT - 2, LIMIT - 1, LIMIT, LIMIT + 1, LIMIT + 2,
            9 * J // 8, 5 * J // 4, 3 * J // 2, 7 * J // 4,
            rng.randrange(J, LIMIT), rng.randrange(LIMIT + 3, 2 * J)]
    exps = (-2, -1, 0, 1, 2) if compact else (-16000, -64, -2, -1, 0, 1, 2, 64, 16000)
    for pc, sig, exp in product((3,) if compact else (3, 2, 0), sigs, exps):
        yield pc, normal(exp, sig-J)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compact', action='store_true')
    parser.add_argument('--seed', type=lambda v: int(v, 0), default=SEED)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/probe_fyl2x_normalization_grid.py',
                            'tools/probe_log_precision.py', 'tools/probe_log_factor_edge.py',
                            'tools/probe_log_rounding_order.py', 'tools/probe_log_signed_holdout.py'))
    plan = canonical_json(list(subjects(args.seed, args.compact)))
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(plan)
    ref = load_reference(start=0x75c00, segment_gap=192)
    rng = Random(args.seed + 1)
    results = []
    for pc, x in json.loads(plan):
        rows, cells = [], []
        for iteration in range(13):
            sig = J if not cells else near_boundary((cell[0] + cell[1]) / 2, rng, pc, 3)
            y = normal(0, sig - J)
            req = dict(operation='fyl2x', x=f'{x:020X}', y=f'{y:020X}', control=f'{0xcff | pc << 8:04X}')
            obs = observe(ref, req)
            assert normal_state(obs)
            rows.append(dict(req, **obs))
            cells.append(coefficient_cell(int(obs['result'], 16), y, pc, 3, None))
            cell = intersection(cells)
            if cell is None or round_grid(*cell, 69)[0] >= round_grid(*cell, 69)[1]:
                break
        results.append(dict(pc=pc, x=f'{x:020X}', cell=[str(v) for v in cell[:2]]+list(cell[2:]) if cell else None, rows=rows))
        if len(results) % 25 == 0:
            print(len(results), sum(r['cell'] is None for r in results), sum(len(r['rows']) for r in results), flush=True)
    assert source_hashes(hashes) == hashes and plan == (out/'plan.json').read_bytes()
    report = dict(schema='palim8087-fyl2x-normalization-grid-v1', native_capture=False, results=results,
                  compact=args.compact, seed=args.seed, plan_sha256=sha256(plan).hexdigest(),
                  source_sha256=hashes, linked_image_sha256=ref[1]['derived_image_sha256'])
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),sum(r['cell'] is None for r in results),sum(len(r['rows']) for r in results))


if __name__ == '__main__':
    main()

