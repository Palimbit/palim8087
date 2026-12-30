# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen independent E8087 challenges for the proposed full-precision path."""
import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_f2xm1_reference import ExponentialMachine, fp, word, real80, display80

from f2xm1_software_words_reference import stages

ARCHIVES = (
    'f2xm1-reference', 'f2xm1-precision-domain', 'f2xm1-reconstruction-observations',
    'f2xm1-seed-followup', 'f2xm1-seed-alias-capture', 'f2xm1-reconstruction-words-followup',
    'f2xm1-quadratic32-followup', 'f2xm1-short-product-followup',
)

SOURCES = (
    'tools/probe_f2xm1_software_words.py',
    'verification/f2xm1_software_words_reference.py',
)


def observed(reference, angle, control):
    machine = ExponentialMachine(reference)
    machine.put(0x100, real80(angle))
    machine.put(0x140, word(control))
    body = (b'\xcd\xf6' + fp(0xd9, 0x2e, 0x140) + fp(0xdb, 0x2e, 0x100)
            + b'\xcd\xf2' + fp(0xd9, 0xf0) + b'\xcd\xf3' + fp(0xd9, 0x36, 0x160)
            + b'\xcd\xf4' + fp(0xdb, 0x3e, 0x110))
    runtime = machine.run(body)
    env = machine.get(0x160, 14)
    status, tag = int.from_bytes(env[2:4], 'little'), int.from_bytes(env[4:6], 'little')
    assert int.from_bytes(env[:2], 'little') == control
    assert status & 0x383F == 0x3820 and tag == 0x3FFF and not machine.events
    return dict(observed=display80(machine.get(0x110, 10)), sw=f'{status:04X}', **runtime)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--exclude-capture', type=Path, action='append', default=[])
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output directory under build required')

    archives = [ROOT/'evidence'/f'{name}.json' for name in ARCHIVES]
    seen = set()
    for path in archives:
        seen.update(row['angle'] for row in json.loads(path.read_bytes())['results'])
    for path in args.exclude_capture:
        data = json.loads(path.read_bytes())
        seen.update(data['results'] if 'results' in data else data)
    inputs = {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in [*archives, *args.exclude_capture]}
    rng = Random(0x8087_F2_66_67)
    by_exponent = {e: 6 if e <= -17 else 64 for e in range(-63, -1)}
    angles = set()
    for e, count in by_exponent.items():
        bucket = set()
        for _ in range(512):
            # Positive normalized inputs, with the full significand varied.
            angle = f'{((e + 16383) << 64) | (1 << 63) | rng.getrandbits(63):020X}'
            if angle not in seen:
                bucket.add(angle)
            if len(bucket) == count:
                break
        assert len(bucket) == count
        angles.update(bucket)
    plan = []
    for angle in sorted(angles):
        profile = stages(int(angle, 16))
        for rc in range(4):
            plan.append(dict(angle=angle, rc=rc, cw=f'{0x03FF | (rc << 10):04X}',
                             predicted=f'{profile["output"]:020X}', factors=profile['decisions']))
    assert len(angles) == 1242 and len(plan) == 4968 and not angles.intersection(seen)
    discovery = json.loads((ROOT/'evidence/f2xm1-neighborhood-analysis.json').read_bytes())
    hashes = source_hashes([*discovery['source_git_lf_sha256'], *SOURCES])
    output.mkdir(parents=True)
    plan_bytes = canonical_json(plan)
    (output/'plan.json').write_bytes(plan_bytes)
    print(f'{len(angles)} arguments, {len(plan)} observations', flush=True)

    reference = load_reference(start=0x60010, segment_gap=64)
    rows = []
    matches = Counter()
    for index, request in enumerate(plan, start=1):
        row = dict(request, **observed(reference, request['angle'], int(request['cw'], 16)))
        rows.append(row)
        matches[row['rc'], bool(row['factors']), row['observed'] == row['predicted']] += 1
        if index % 500 == 0:
            print(f'{index}/{len(plan)}', flush=True)
    assert source_hashes(hashes) == hashes
    assert (output/'plan.json').read_bytes() == plan_bytes
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p,h in inputs.items())
    report = dict(schema='palim8087-f2xm1-software-words-v1', passed=True, native_capture=False,
                  numeric_rtl_enabled=False, tool_inputs_sha256=inputs, source_git_lf_sha256=hashes,
                  linked_image_sha256=reference[1]['derived_image_sha256'],
                  plan_sha256=hashlib.sha256(plan_bytes).hexdigest(),
                  match_counts={str(key): value for key,value in sorted(matches.items())}, results=rows)
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(report['match_counts']), flush=True)


if __name__ == '__main__':
    main()
