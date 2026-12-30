# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify compiled FNSTENV observation layout without predicting original IR/B."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()


def verify(manifest):
    modules=[m for m in manifest['modules'] if m['tag']=='EIR00']
    assert len(modules)==1
    cases=modules[0]['cases'];assert len(cases)==18
    expected={f'FNSTENV-{state}-flag{flag}' for flag in range(6) for state in ['masked-IEM0','masked-IEM1','pending-IEM1']}
    assert {c['name'] for c in cases}==expected
    rows=[]
    for c in cases:
        assert c['group']=='EIR' and c['cw']=='03FF' and c['capture']==22 and not c['timing'] and c['stack80']==[]
        code=bytes.fromhex(c['compiled_code_le']);assert len(code)==29
        flag=int(c['name'][-1]);state=c['name'].removeprefix('FNSTENV-').rsplit('-flag',1)[0]
        env=bytes.fromhex(c['memory_le']);assert len(env)==14
        cw=0x37f if state=='masked-IEM0' else 0x3ff^(1<<flag) if state=='pending-IEM1' else 0x3ff
        assert int.from_bytes(env[:2],'little')==cw and int.from_bytes(env[2:4],'little')==(flag<<11)|(1<<flag)
        assert env[4:]==bytes.fromhex('ffff4523451378560040')
        assert code[:2]==b'\xd9\x26' and code[4]==0xbb
        assert code[7:9]==code[17:19]==code[27:29]==b'\xff\xd3'
        assert code[9:11]==code[19:21]==b'\xdd\x3e'
        assert code[13:15]==b'\xd9\x36' and code[23:25]==b'\xd9\x3e'
        targets=[int.from_bytes(code[n:n+2],'little') for n in [11,15,21,25]]
        assert targets==[targets[0]+n for n in [0,2,16,18]],targets
        assert targets[-1]+4<=65536
        rows.append(dict(module='EIR00',id=c['id'],name=c['name'],loaded_CW=f'{cw:04X}',
            capture_bytes=22,code_bytes=29,compiled_code_sha256=sha(code),
            before_SW=0,environment=2,after_SW=16,after_CW=18,sentinel=20))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    raw=args.manifest.read_bytes();manifest=json.loads(raw);rows=verify(manifest)
    mutations=['missing-case','wrong-input-mask','wrong-flag','WAIT-entry','wrong-store-opcode','missing-delay','overlap-after-SW','short-capture']
    for name in mutations:
        damaged=copy.deepcopy(manifest);cases=next(m['cases'] for m in damaged['modules'] if m['tag']=='EIR00');c=cases[0]
        code=bytearray.fromhex(c['compiled_code_le']);env=bytearray.fromhex(c['memory_le'])
        if name=='missing-case':cases.pop()
        elif name=='wrong-input-mask':env[0]^=1
        elif name=='wrong-flag':env[2]^=2
        elif name=='WAIT-entry':code[0]=0x9b
        elif name=='wrong-store-opcode':code[14]=0x3e
        elif name=='missing-delay':code[17:19]=b'\x90\x90'
        elif name=='overlap-after-SW':code[21:23]=code[15:17]
        elif name=='short-capture':c['capture']=20
        c['compiled_code_le']=code.hex();c['memory_le']=env.hex()
        try:verify(damaged)
        except AssertionError:pass
        else:raise AssertionError('undetected '+name)
    sources=['tools/plan_fnstenv_observations.py','verification/probe_suite_cases.py','diagnostics/suite_runner.asm',
             'tools/build_8087_suite.py','tools/check_8087_suite.py','verification/suite_dos_harness.py']
    result=dict(schema='palim8087-FNSTENV-observation-plan-v1',suite_id=manifest['suite_id'],
        manifest_sha256=sha(raw),cases=rows,corruption_controls_rejected=mutations,
        source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},
        native_verdict='INCONCLUSIVE',hardware_executed=False,pin_capture_prepared=False,
        physical_questions=['After saved old environment, does FNSTENV clear IR/B or inhibit BUSY/INT separately?',
            'Does the actual BUSY pin allow the documented following WAIT with a previously confirmed pending fault?'],
        limitations='No WAIT/FNENI in pending observation body. The collector clears exceptions before its cleanup WAIT. Delays do not prove completion; interpret only after checking initial SW, stored header and final snapshots. Synthetic harness does not model FNSTENV mask-all; its values validate collection, never native answers. Native BUSY/INT needs actual pin capture, not SW.B.')
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,cases=len(rows),corruptions_rejected=len(mutations),native_verdict='INCONCLUSIVE')))


if __name__=='__main__':main()
