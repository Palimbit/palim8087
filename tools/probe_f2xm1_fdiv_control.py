# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen FDIV PC/RC control using an existing positive normal DOS fixture."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
from run_e8087_reference import Machine, load_reference, fp, word, real80, display80

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists() or out.with_suffix('.plan.json').exists():
        p.error('new build file and plan required')
    prior = ROOT/'evidence/f2xm1-control-witnesses.json'
    capture = json.loads(prior.read_text())
    delivery = json.loads((ROOT/'evidence/dos-campaign-f2xm1-residual-pairs.json').read_text())
    manifest_path = Path(delivery['delivery_directory'])/'manifest.json'
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest() == delivery['manifest_sha256']
    manifest = json.loads(manifest_path.read_text())
    top, bottom = '3FFFE000000000000000', '3FFEA000000000000000'
    present = {(tuple(v['stack80']), v['cw']) for mod in manifest['modules'] if mod['kind'] == 'suite'
               for v in mod['cases'] if len(v['code']) == 1 and v['code'][0].replace(' ', '').lower() == 'd8f1'}
    def positive_normal(raw):
        assert 0 < raw >> 64 < 32767 and raw & (1 << 63)
        return m.F(raw & ((1 << 64)-1))*m.F(2)**((raw >> 64)-16383-63)
    exact = positive_normal(int(top, 16))/positive_normal(int(bottom, 16))
    assert exact == m.F(14, 5)
    plan = []
    for pc in [0, 2, 3]:
        for rc in range(4):
            cw = f'{0xff|(pc << 8)|(rc << 10):04X}'
            assert ((top, bottom), cw) in present
            rounded = m.quantize(exact, {0:24, 2:53, 3:64}[pc], ['nearest', 'floor', 'ceil', 'floor'][rc])
            plan.append(dict(pc=pc, rc=rc, cw=cw, top=top, bottom=bottom,
                             mathematical_prediction=f'{m.packet(rounded):020X}'))
    sources = sorted(set(capture['source_git_lf_sha256']) | {'tools/probe_f2xm1_fdiv_control.py'})
    frozen = {s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for s in sources}
    for s, h in capture['source_git_lf_sha256'].items():
        assert frozen[s] == h
    inputs = {str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in [prior, manifest_path]}
    encoded = json.dumps(plan, separators=(',', ':')).encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    plan_path = out.with_suffix('.plan.json')
    plan_path.write_bytes(encoded)
    reference = load_reference()
    results = []
    for request in plan:
        machine = Machine(reference)
        machine.put(0x100, real80(top)); machine.put(0x120, real80(bottom))
        machine.put(0x140, word(int(request['cw'], 16)))
        body = fp(0xd9, 0x2e, 0x140)+fp(0xdb, 0x2e, 0x120)+fp(0xdb, 0x2e, 0x100)+fp(0xd8, 0xf1)
        body += fp(0xd9, 0x36, 0x160)+fp(0xdb, 0x3e, 0x180)
        run = machine.run(body)
        env = machine.get(0x160, 14)
        assert int.from_bytes(env[:2], 'little') == int(request['cw'], 16)
        assert int.from_bytes(env[2:4], 'little') & 0x383f == 0x3020
        actual = display80(machine.get(0x180, 10))
        results.append(dict(**request, result=actual, matches_prediction=actual == request['mathematical_prediction'],
                            sw=f'{int.from_bytes(env[2:4], "little"):04X}', **run))
    for s, h in frozen.items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == h
    for s, h in inputs.items():
        assert hashlib.sha256(Path(s).read_bytes()).hexdigest() == h
    assert plan_path.read_bytes() == encoded
    result = dict(schema='palim8087-f2xm1-fdiv-control-observations-v1', capture_checks_passed=True,
                  cases=len(results), results=results, mismatches=sum(not r['matches_prediction'] for r in results),
                  frozen_before_capture=True, plan_sha256=hashlib.sha256(encoded).hexdigest(),
                  source_git_lf_sha256=frozen, input_receipts_sha256=inputs, linker=reference[1],
                  all_requests_already_in_DOS_campaign=True, DOS_suite_id=manifest['suite_id'],
                  native_capture=False, original_controls_qualified=False, RTL_changed=False,
                  qualification='One external FDIV14/5 fixture, three PC/four RC, masked software control. Correctness would validate this control only, not all arithmetic, J14 internal operands or native F2XM1 semantics. No private arithmetic source read/adapted.')
    out.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(cases=12, mismatches=result['mismatches'])))


if __name__ == '__main__':
    main()
