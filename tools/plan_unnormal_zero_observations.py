# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the compiled PC64 unnormal/true-zero observation inventory; no chip verdict."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()


def verify(manifest):
    cases=next(m['cases'] for m in manifest['modules'] if m['tag']=='UZR00');assert len(cases)==384
    by_name={c['name']:c for c in cases};assert len(by_name)==384;rows=[]
    for leading in [1,32,63]:
        for exponent in [leading+1,16383]:
            for sign in range(2):
                for zero_sign in range(2):
                    for reverse in range(2):
                        for label,opcode in [('FADD','D8C1'),('FSUB','D8E1')]:
                            for rc in range(4):
                                name=f'unnormal-zero-lz{leading}-exp{exponent}-s{sign}-z{zero_sign}-rev{reverse}-{label}-rc{rc}'
                                c=by_name[name];assert c['group']=='UZR' and c['cw']==f'{0x3ff|(rc<<10):04X}' and c['capture']==0 and not c['timing']
                                x=(sign<<79)|(exponent<<64)|(((1<<64)-1)>>leading);z=zero_sign<<79
                                assert c['stack80']==[f'{v:020X}' for v in ([z,x] if reverse else [x,z])]
                                assert c['memory_le']=='' and c['compiled_code_le']==opcode
                                assert exponent-leading>=1
                                rows.append(dict(id=c['id'],name=name,module='UZR00',compiled_code_sha256=sha(bytes.fromhex(opcode))))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    raw=args.manifest.read_bytes();manifest=json.loads(raw);rows=verify(manifest)
    mutations=['missing-case','wrong-PC','unmasked-case','wrong-operation','wrong-zero-sign','normalizes-input','wrong-order','memory-capture']
    for name in mutations:
        damaged=copy.deepcopy(manifest);cases=next(m['cases'] for m in damaged['modules'] if m['tag']=='UZR00');c=cases[0]
        if name=='missing-case':cases.pop()
        elif name=='wrong-PC':c['cw']='02FF'
        elif name=='unmasked-case':c['cw']='03FE'
        elif name=='wrong-operation':c['compiled_code_le']='D8C9'
        elif name=='wrong-zero-sign':c['stack80'][1]='80000000000000000000'
        elif name=='normalizes-input':c['stack80'][0]='00018000000000000000'
        elif name=='wrong-order':c['stack80'].reverse()
        elif name=='memory-capture':c['capture']=2
        try:verify(damaged)
        except (AssertionError,KeyError):pass
        else:raise AssertionError('undetected '+name)
    sources=['tools/plan_unnormal_zero_observations.py','verification/probe_suite_cases.py','diagnostics/suite_runner.asm','tools/build_8087_suite.py']
    data=dict(schema='palim8087-unnormal-zero-observation-plan-v1',suite_id=manifest['suite_id'],manifest_sha256=sha(raw),cases=rows,
        corruption_controls_rejected=mutations,source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},
        hardware_executed=False,native_verdict='INCONCLUSIVE',native_timing_qualified=False,
        limitations='Input and compiled inventory validation only. Raw original80-bit payloads/flags collected at PC64, both zero and unnormal signs/order/RC, two exponents and three leading-zero counts. No original chip answer or clock assumed; full-native and later-x87 results remain distinct.')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,cases=len(rows),corruptions_rejected=len(mutations),native_verdict='INCONCLUSIVE')))


if __name__=='__main__':main()
