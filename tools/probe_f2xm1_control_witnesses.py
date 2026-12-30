# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze PC/RC sensitivity observations for already-prepared DOS witnesses."""
import argparse
import hashlib
import json
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine, load_reference, fp, word, real80, display80

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists() or out.with_suffix('.plan.json').exists():
        p.error('new build file and plan required')
    pairs_path = ROOT/'evidence/f2xm1-residual-pair-observations.json'
    delivery_path = ROOT/'evidence/dos-campaign-f2xm1-residual-pairs.json'
    pairs = json.loads(pairs_path.read_text())
    delivery = json.loads(delivery_path.read_text())
    manifest_path = Path(delivery['delivery_directory'])/'manifest.json'
    assert sha(manifest_path) == delivery['manifest_sha256']
    manifest = json.loads(manifest_path.read_text())
    present = {(v['stack80'][0], v['cw']) for mod in manifest['modules'] if mod['kind'] == 'suite'
               for v in mod['cases'] if v['code'] == ['d9 f0'] and len(v['stack80']) == 1}
    cws = {f'{0xff|(pc << 8)|(rc << 10):04X}' for pc in [0, 2, 3] for rc in range(4)}
    selected = [pair for pair in pairs['pairs'] if all((pair['angle'], cw) in present for cw in cws)]
    assert len(selected) == 28
    failures = {pair['angle'] for pair in pairs['pairs'] if pair['previous_result'] != pair['predicted_original']}
    assert len(failures) == 21 and failures <= {pair['angle'] for pair in selected}
    sources = list(pairs['source_git_lf_sha256'])+['tools/probe_f2xm1_control_witnesses.py']
    sources = sorted(set(sources))
    frozen = {s: hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for s in sources}
    for s, h in pairs['source_git_lf_sha256'].items():
        assert frozen[s] == h
    inputs = {str(path): sha(path) for path in [pairs_path, delivery_path, manifest_path]}
    plan = [dict(angle=pair['angle'], pc=pc, rc=rc, cw=f'{0xff|(pc << 8)|(rc << 10):04X}',
                 baseline_PC3_RC0=pair['previous_result'],
                 role='pending-discrepancy' if pair['angle'] in failures else 'previously-matching-control')
            for pair in selected for pc in [0, 2, 3] for rc in range(4)]
    encoded = json.dumps(plan, separators=(',', ':')).encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    plan_path = out.with_suffix('.plan.json')
    plan_path.write_bytes(encoded)
    reference = load_reference()
    results = []
    for index, request in enumerate(plan):
        machine = ExponentialMachine(reference)
        machine.put(0x100, real80(request['angle']))
        machine.put(0x140, word(int(request['cw'], 16)))
        body = b'\xcd\xf6'+fp(0xd9, 0x2e, 0x140)+fp(0xdb, 0x2e, 0x100)+b'\xcd\xf2'+fp(0xd9, 0xf0)
        body += b'\xcd\xf3'+fp(0xd9, 0x36, 0x160)+b'\xcd\xf4'+fp(0xdb, 0x3e, 0x110)
        run = machine.run(body)
        env = machine.get(0x160, 14)
        actual = display80(machine.get(0x110, 10))
        assert int.from_bytes(env[:2], 'little') == int(request['cw'], 16)
        assert int.from_bytes(env[2:4], 'little') & 0x383f == 0x3820 and not machine.events
        results.append(dict(**request, result=actual, same_as_PC3_RC0=actual == request['baseline_PC3_RC0'],
                            sw=f'{int.from_bytes(env[2:4], "little"):04X}', **run))
        if (index+1) % 84 == 0:
            print(json.dumps(dict(captured=index+1, total=len(plan))), flush=True)
    assert plan_path.read_bytes() == encoded
    for s, h in frozen.items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == h
    for s, h in inputs.items():
        assert sha(Path(s)) == h
    by_angle = []
    for pair in selected:
        rows = [r for r in results if r['angle'] == pair['angle']]
        assert len(rows) == 12
        replay = next(r for r in rows if r['pc'] == 3 and r['rc'] == 0)
        assert replay['same_as_PC3_RC0']
        by_angle.append(dict(angle=pair['angle'], role=rows[0]['role'],
                             distinct_results=len({r['result'] for r in rows}),
                             results_by_CW={r['cw']: r['result'] for r in rows}))
    result = dict(schema='palim8087-f2xm1-control-witness-observations-v1', capture_checks_passed=True,
                  cases=len(results), angles=len(selected), pending_angles=21, control_angles=7,
                  results=results, by_angle=by_angle, changed_from_PC3_RC0=sum(not r['same_as_PC3_RC0'] for r in results),
                  frozen_before_capture=True, plan_sha256=hashlib.sha256(encoded).hexdigest(),
                  source_git_lf_sha256=frozen, input_receipts_sha256=inputs, linker=reference[1],
                  DOS_suite_id=manifest['suite_id'], all_requests_already_in_DOS_campaign=True,
                  native_capture=False, original_controls_qualified=False, RTL_changed=False,
                  qualification='Masked software PC/RC sensitivity of28 already-prepared witnesses. PC3/RC0 replay fixed before capture. Common baseline is an observation comparator, not a directed/reduced precision oracle. No private arithmetic disassembly or original control identification. No original chip result or timing claim.')
    out.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(cases=len(results), changed=result['changed_from_PC3_RC0'],
                         varying_angles=sum(r['distinct_results'] > 1 for r in by_angle))))


if __name__ == '__main__':
    main()
