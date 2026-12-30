# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the unimplemented FYL2XP1 boundary between normal and tiny products."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from check_log_precision_exception import observe
from log_tiny_normal_reference import J, evaluate


def plan():
    rng = Random(0x8087F361)
    for base, exponent, pc, rc, sx, sy in product(
        (0, 1), (-79, -128, -129, -1024, -16382), (0, 2, 3), range(4), range(2), range(2),
    ):
        for xm, ym in ((0, 0), (1, J - 1), (J - 1, 0), (rng.randrange(J), rng.randrange(J))):
            x = normal(exponent, xm, sx)
            y = normal(base - exponent - 16383, ym, sy)
            cw = 0xff | pc << 8 | rc << 10
            # A two-bit change of scale leaves the significands and rounder
            # unchanged for a normal result and bypasses the model's guard.
            shifted, flags, tag, c1 = evaluate(x, y + (2 << 64), cw)
            value = shifted - (2 << 64) if (shifted >> 64 & 32767) > 2 else None
            yield dict(x=f'{x:020X}', y=f'{y:020X}', control=f'{cw:04X}', base=base, x_exponent=exponent,
                       predicted=f'{value:020X}' if value is not None else None,
                       expected_c1=c1 if value is not None else None, flags=flags, tag_expected=tag)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    sources = (*SOURCE_FILES, 'tools/check_log_precision_exception.py',
               'tools/probe_log_tiny_product_boundary.py', 'verification/log_tiny_normal_reference.py')
    hashes = source_hashes(sources)
    rows = list(plan())
    frozen = canonical_json(rows)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    reference = load_reference(start=0x75f00, segment_gap=240)
    counts, results = Counter(), []
    for row in rows:
        x, y, cw = (int(row[key], 16) for key in ('x', 'y', 'control'))
        result = observe(reference, 'fyl2xp1', x, y, cw)
        status = int(result['sw'], 16)
        word = int(result['result'], 16)
        if row['predicted']:
            expected_status = 0x3800 | row['flags'] | row['expected_c1'] << 9
            match = (row['predicted'] == result['result'] and status & 0x3a3f == expected_status
                     and result['tag'] == row['tag_expected'] and not result['events'])
            group = 'normal-match' if match else 'normal-discrepancy'
        elif (word >> 64 & 32767) or word & J:
            group = 'tiny-exponent-witness'
        else:
            group = 'subnormal-U' if status & 16 else 'subnormal-P-only'
        counts[f"base-{row['base']}/{group}"] += 1
        results.append(dict(row, **result, classification=group))
    assert source_hashes(sources) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-log-tiny-normal-u-scout-v2', counts=counts, results=results,
                  native_capture=False, rtl_tested=False, source_sha256=hashes,
                  plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=reference[1]['derived_image_sha256'])
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(counts, flush=True)


if __name__ == '__main__':
    main()
