# SPDX-License-Identifier: GPL-3.0-or-later
"""Test incoming and final C1 for admitted masked PC64 F2XM1."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_directed_conditions import observe
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_division_exact_reference import DIVISORS
from f2xm1_full_masked_reference import admission


def plan(captures):
    rng = Random(0x8087_C164)
    for rc in range(4):
        rows = [row for capture in captures for row in capture['results']
                if row['rc'] == rc and row['candidate'] is not None]
        selected = [*rng.sample([row for row in rows if row['family'] == 'interior'], 24),
                    *rng.sample([row for row in rows if row['family'] != 'interior'], 24)]
        for row in selected:
            raw = int(row['raw'], 16)
            result, _ = admission(raw, rc)
            assert row['candidate'] == f'{result:020X}'
            yield dict(raw=row['raw'], rc=rc, pc=3, cw=f'{0x3ff | rc << 10:04X}',
                       candidate=row['candidate'], family=row['family'],
                       candidate_c1=0 if rc in (1, 3) else None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for option in ('output', 'directed', 'nearest'):
        cli.add_argument('--'+option, type=Path, required=True)
    args = cli.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        cli.error('new build directory required')
    files = (*SOURCE_FILES, 'tools/probe_f2xm1_full_conditions.py',
             'tools/probe_f2xm1_directed_conditions.py', 'tools/probe_f2xm1_division_boundary.py',
             'verification/context_reference.py', 'verification/f2xm1_division_exact_reference.py',
             'verification/f2xm1_full_masked_reference.py', 'verification/f2xm1_full_directed_reference.py')
    hashes = source_hashes(files)
    inputs = {name: path.read_bytes() for name, path in
              (('directed', args.directed), ('nearest', args.nearest))}
    captures = [json.loads(raw) for raw in inputs.values()]
    for capture in captures:
        assert capture['passed'] and not capture['native_capture']
        assert source_hashes(capture['sources_sha256']) == capture['sources_sha256']
    frozen = canonical_json(list(plan(captures)))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference = load_reference()
    counts = {rc: Counter() for rc in range(4)}
    results = []
    for row in json.loads(frozen):
        rc = row['rc']
        outputs = [observe(reference, row, incoming) for incoming in (0, 1)]
        assert outputs[0] == outputs[1], (row, outputs)
        output = outputs[0]
        assert output['result'] == row['candidate'] and output['tags'] == 'BFFF'
        assert output['flags'] == (48 if rc in (0, 3) else 32)
        if row['candidate_c1'] is not None:
            assert output['c1'] == row['candidate_c1']
        controls = []
        for divisor in DIVISORS:
            pair = [observe(reference, row, incoming, divisor, 3) for incoming in (0, 1)]
            assert pair[0] == pair[1], (row, pair)
            counts[rc]['explicit-word-agrees'] += pair[0]['result'] == row['candidate']
            counts[rc]['explicit-C1-agrees'] += pair[0]['c1'] == output['c1']
            if row['candidate_c1'] is not None:
                assert pair[0]['c1'] == row['candidate_c1']
            controls.append(pair[0])
        counts[rc]['arguments'] += 1
        counts[rc][f'observed-C1-{output["c1"]}'] += 1
        results.append(dict(row, f2xm1=output, explicit=controls))
    assert source_hashes(files) == hashes and (out/'plan.json').read_bytes() == frozen
    receipt = dict(schema='palim8087-f2xm1-full-conditions-v1', passed=True, native_capture=False,
                   cases=len(results), runs=6*len(results), counts=counts, sources_sha256=hashes,
                   plan_sha256=sha256(frozen).hexdigest(), inputs_sha256={k:sha256(v).hexdigest() for k,v in inputs.items()},
                   linked_image_sha256=reference[1]['derived_image_sha256'], results=results)
    (out/'result.json').write_text(json.dumps(receipt, indent=2)+'\n', encoding='ascii', newline='\n')
    print(json.dumps(dict(cases=len(results), runs=receipt['runs'], counts=counts)))


if __name__ == '__main__':
    main()
