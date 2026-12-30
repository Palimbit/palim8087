# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the FPTAN route boundaries without fitting to their answers."""
import argparse
from hashlib import sha256
from pathlib import Path
from random import Random

from build_storage import is_build_output
from fptan_software_candidate_reference import OFFSETS
from fptan_reconstruction_reference import angle_words
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fptan_precision import PrecisionMachine, fp, real80, word
from tangent_reference import LIMIT

ONE = 1 << 63


def plan():
    rng = Random(0x8087_F2)
    angles = {}
    for k in range(1, 67):
        exponent = (16383 - k) << 64
        for fraction in (ONE, ONE + 1, 4 * ONE // 3, 4 * ONE // 3 + 1, 2 * ONE - 2,
                         2 * ONE - 1, rng.randrange(ONE, 2 * ONE)):
            raw = exponent | fraction
            if raw <= LIMIT:
                angles[raw] = 'scale'
    for i, (word67, offset) in enumerate(zip(angle_words('floor67'), OFFSETS)):
        center = ((16382 - i) << 64) | ((word67 + offset) // 8)
        for raw in range(center - 4, min(center + 4, LIMIT) + 1):
            angles[raw] = 'rotation'
    for raw in range(LIMIT - 5, LIMIT + 1):
        angles[raw] = 'upper'
    for raw, family in sorted(angles.items()):
        yield dict(angle=f'{raw:020X}', family=family, cw='03FF')
        k = 16383 - (raw >> 64)
        if family != 'scale' or k in (16, 17, 62, 63, 64, 65):
            # Cross the route boundaries with PC, RC, PM and IEM changes.
            for cw in (0x007f, 0x04ff, 0x0a7f, 0x0eff, 0x035f, 0x0bdf):
                yield dict(angle=f'{raw:020X}', family=family, cw=f'{cw:04X}')


def observe(reference, row):
    machine = PrecisionMachine(reference)
    machine.put(0x100, real80(row['angle']))
    machine.put(0x140, word(int(row['cw'], 16)))
    machine.run(b'\xcd\xf6' + fp(0xd9, 0x2e, 0x140) + fp(0xdb, 0x2e, 0x100)
                + b'\xcd\xf2' + fp(0xd9, 0xf2) + b'\xcd\xf3' + fp(0xdd, 0x36, 0x180))
    state = machine.get(0x180, 94)
    cw, sw, tag = (int.from_bytes(state[i:i+2], 'little') for i in (0, 2, 4))
    x, y = (f'{int.from_bytes(state[i:i+10], "little"):020X}' for i in (14, 24))
    assert cw == int(row['cw'], 16) and sw & 0x383f == 0x3020 and tag == 0x0fff, row
    events = ['fptan'] if not cw & 0xa0 else []
    assert machine.events == events, row
    return dict(row, x=x, y=y, sw=f'{sw:04X}', tag=f'{tag:04X}', handler_events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((
        'tools/probe_fptan_boundaries.py', 'tools/probe_fptan_precision.py',
        'tools/probe_f2xm1_neighborhood.py', 'tools/run_e8087_reference.py',
        'verification/fptan_reconstruction_reference.py',
        'verification/fptan_software_candidate_reference.py',
    ))
    requests = list(plan())
    assert len({(row['angle'], row['cw']) for row in requests}) == len(requests)
    frozen = canonical_json(requests)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    reference = load_reference(start=0x76000, segment_gap=192)
    results = [observe(reference, row) for row in requests]
    assert source_hashes(hashes) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-fptan-boundaries-v1', native_capture=False,
                  plan_sha256=sha256(frozen).hexdigest(), source_sha256=hashes,
                  linked_image_sha256=reference[1]['derived_image_sha256'], results=results)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(f'{len(results)} observations, {len({row["angle"] for row in results})} angles', flush=True)


if __name__ == '__main__':
    main()
