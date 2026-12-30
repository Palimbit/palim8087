# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the compiled UZS inventory, with no chip result/timing verdict."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()


def verify(manifest):
    cases=[c for m in manifest['modules'] if m['tag'].startswith('UZS') for c in m['cases']]
    assert len(cases)==1536
    lookup={c['name']:c for c in cases};assert len(lookup)==len(cases);rows=[]
    for leading in [1,32,63]:
        for exponent in [1,16383]:
            for signs in range(4):
                x=((signs&1)<<79)|(exponent<<64)|(((1<<64)-1)>>leading)
                for reverse in range(2):
                    for infinity in range(2):
                        y=((signs>>1)<<79)|(0x7fff8000000000000000 if infinity else 0)
                        for op,opcode in enumerate(['D8C1','D8E1','D8C9','D8F1']):
                            for affine in range(2):
                                for masks in [63,58]:
                                    name=f'unnormal-special-lz{leading}-exp{exponent}-s{signs}-rev{reverse}-inf{infinity}-op{op}-ic{affine}-m{masks}'
                                    c=lookup[name];pc=[0,2,3][(leading+op+reverse+affine)%3];rc=(leading+signs+op+affine)%4
                                    cw=0xc0|masks|(pc<<8)|(rc<<10)|(affine<<12)
                                    assert c['cw']==f'{cw:04X}' and cw&128
                                    assert c['group']=='UZS' and not c['timing'] and c['capture']==0
                                    assert c['stack80']==[f'{v:020X}' for v in ([y,x] if reverse else [x,y])]
                                    assert c['memory_le']=='' and c['compiled_code_le']==opcode
                                    rows.append(dict(id=c['id'],name=name,compiled_code_sha256=sha(bytes.fromhex(opcode))))
    dz=[c for module in manifest['modules'] if module['tag']=='UZD00' for c in module['cases']]
    assert len(dz)==32
    lookup={c['name']:c for c in dz};assert len(lookup)==32
    for esc,bits in [(0xd8,32),(0xdc,64)]:
        for sign in range(2):
            for zero in range(2):
                for masks in [63,61,59,57]:
                    name=f'memory-D-Z-b{bits}-s{sign}-z{zero}-m{masks}'
                    c=lookup[name];assert c['group']=='UZD' and c['cw']==f'{0x1380|masks:04X}'
                    assert c['stack80']==[f'{zero<<79:020X}'] and c['capture']==0 and not c['timing']
                    assert c['memory_le']==((sign<<(bits-1))|1).to_bytes(bits//8,'little').hex().upper()
                    body=bytes.fromhex(c['compiled_code_le']);assert len(body)==4 and body[:2]==bytes([esc,0x3e])
                    assert c['code']==[f'{esc:02x}3e','@mem_in+0']
                    rows.append(dict(id=c['id'],name=name,compiled_code_sha256=sha(body)))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    raw=args.manifest.read_bytes();m=json.loads(raw);rows=verify(m)
    controls=['missing-case','wrong-IEM','wrong-masks','wrong-operation','pseudo-zero','raw-denormal','wrong-order','timed-unmasked','missing-D-Z','wrong-D-Z-source','wrong-D-Z-direction']
    for name in controls:
        damaged=copy.deepcopy(m);module=next(m for m in damaged['modules'] if m['tag']=='UZS00');c=module['cases'][0]
        if name=='missing-case':module['cases'].pop()
        elif name=='wrong-IEM':c['cw']=f'{int(c["cw"],16)&~128:04X}'
        elif name=='wrong-masks':c['cw']=f'{int(c["cw"],16)^4:04X}'
        elif name=='wrong-operation':c['compiled_code_le']='D8F9'
        elif name=='pseudo-zero':c['stack80'][0]='00010000000000000000'
        elif name=='raw-denormal':c['stack80'][0]='00007FFFFFFFFFFFFFFF'
        elif name=='wrong-order':c['stack80'].reverse()
        elif name=='timed-unmasked':c['timing']=True
        elif name=='missing-D-Z':next(m for m in damaged['modules'] if m['tag']=='UZD00')['cases'].pop()
        elif name=='wrong-D-Z-source':next(m for m in damaged['modules'] if m['tag']=='UZD00')['cases'][0]['memory_le']='00000000'
        elif name=='wrong-D-Z-direction':
            c=next(m for m in damaged['modules'] if m['tag']=='UZD00')['cases'][0];c['compiled_code_le']='D836'+c['compiled_code_le'][4:]
        try:verify(damaged)
        except (AssertionError,KeyError):pass
        else:raise AssertionError('undetected '+name)
    sources=['tools/plan_unnormal_special_observations.py','verification/probe_suite_cases.py','diagnostics/suite_runner.asm','tools/build_8087_suite.py']
    result=dict(schema='palim8087-unnormal-special-observation-plan-v1',suite_id=m['suite_id'],manifest_sha256=sha(raw),cases=rows,UZS_cases=1536,UZD_cases=32,
        corruption_controls_rejected=controls,source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},
        hardware_executed=False,native_verdict='INCONCLUSIVE',native_timing_qualified=False,
        limitations='Compiled inputs, mode/IEM and operation inventory only. UZS fully masked or I/Z unmasked; UZD memory denormal / true-zero observes unqualified D/Z combinations. IEM1 and bounded no-WAIT collection/recovery. Original raw results/flags pending; no external chip answers or latency embedded.')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,cases=len(rows),corruptions_rejected=len(controls),native_verdict='INCONCLUSIVE')))


if __name__=='__main__':main()
