# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze external residual PC/RC observations for existing paired witnesses."""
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
    original_path = ROOT/'evidence/f2xm1-control-witnesses.json'
    delivery_path = ROOT/'evidence/dos-campaign-f2xm1-residual-pairs.json'
    pairs = json.loads(pairs_path.read_text())
    original = json.loads(original_path.read_text())
    delivery = json.loads(delivery_path.read_text())
    manifest_path = Path(delivery['delivery_directory'])/'manifest.json'
    assert sha(manifest_path) == delivery['manifest_sha256']
    manifest = json.loads(manifest_path.read_text())
    angles = {r['angle'] for r in original['by_angle']}
    selected = [p for p in pairs['pairs'] if p['angle'] in angles]
    residues = sorted({p['residual_input'] for p in selected})
    assert len(selected) == len(residues) == 28
    previous = {(r['angle'], r['rc']):r['result'] for r in pairs['results'] if r['role'] == 'residual'}
    present = {(v['stack80'][0], v['cw']) for mod in manifest['modules'] if mod['kind'] == 'suite'
               for v in mod['cases'] if len(v['code']) == 1 and v['code'][0].replace(' ', '').lower() == 'd9f0'
               and len(v['stack80']) == 1}
    plan = [dict(angle=angle, pc=pc, rc=rc, cw=f'{0xff|(pc << 8)|(rc << 10):04X}',
                 PC3_same_RC_baseline=previous[angle, rc],
                 external_domain='tiny' if int(angle,16) >> 64 <= 16319 else 'ordinary')
            for angle in residues for pc in [0,2,3] for rc in range(4)]
    assert all((r['angle'], r['cw']) in present for r in plan)
    sources = sorted(set(original['source_git_lf_sha256']) | {'tools/probe_f2xm1_residual_controls.py'})
    frozen = {s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources}
    for s,h in original['source_git_lf_sha256'].items():
        assert frozen[s] == h
    inputs = {str(path):sha(path) for path in [pairs_path,original_path,delivery_path,manifest_path]}
    encoded = json.dumps(plan, separators=(',',':')).encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    plan_path = out.with_suffix('.plan.json')
    plan_path.write_bytes(encoded)
    reference = load_reference()
    results = []
    for index, request in enumerate(plan):
        machine = ExponentialMachine(reference)
        machine.put(0x100, real80(request['angle'])); machine.put(0x140, word(int(request['cw'],16)))
        body = b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body += b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run = machine.run(body)
        env = machine.get(0x160,14)
        actual = display80(machine.get(0x110,10))
        assert int.from_bytes(env[:2],'little') == int(request['cw'],16)
        assert int.from_bytes(env[2:4],'little') & 0x383f == 0x3820 and not machine.events
        same = actual == request['PC3_same_RC_baseline']
        if request['pc'] == 3:
            assert same
        results.append(dict(**request,result=actual,same_as_PC3=same,
                            sw=f'{int.from_bytes(env[2:4],"little"):04X}',**run))
        if (index+1) % 84 == 0:
            print(json.dumps(dict(captured=index+1,total=len(plan))),flush=True)
    assert plan_path.read_bytes() == encoded
    for s,h in frozen.items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() == h
    for s,h in inputs.items():
        assert sha(Path(s)) == h
    result = dict(schema='palim8087-f2xm1-residual-control-observations-v1',capture_checks_passed=True,
                  cases=len(results),residues=len(residues),selected_pairs=selected,results=results,
                  stable_PC3_replays=sum(r['pc'] == 3 for r in results),
                  changed_from_PC3=sum(not r['same_as_PC3'] for r in results),
                  frozen_before_capture=True,plan_sha256=hashlib.sha256(encoded).hexdigest(),
                  source_git_lf_sha256=frozen,input_receipts_sha256=inputs,linker=reference[1],
                  all_requests_already_in_DOS_campaign=True,DOS_suite_id=manifest['suite_id'],
                  native_capture=False,original_controls_qualified=False,RTL_changed=False,
                  qualification='External residue software calls only. PC3 replay baseline is frozen from prior paired observations. Residue input is own-model RNE64; no equivalence to internal seed, reduced-PC reducer, helper state or native rounding is established. No private arithmetic source read/adapted.')
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(results),stable_PC3_replays=result['stable_PC3_replays'],changed=result['changed_from_PC3'])))


if __name__ == '__main__':
    main()
