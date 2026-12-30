# SPDX-License-Identifier: GPL-3.0-or-later
"""E8087 rounding-direction boundary observations for R2 follow-up.

Retain every mismatching underflow as an exclusion rather than changing the
existing U policy or equating software observations with original hardware.
"""
import argparse
from collections import Counter
from itertools import product
import hashlib
import json
from pathlib import Path

from build_storage import is_build_output
from probe_p87next_c1 import ROOT, plan as prior_plan
from probe_fptan_precision import PrecisionMachine, load_reference, fp, word
from arithmetic_reference import number, evaluate

J=1<<63
SOURCES=('tools/probe_round_c1_boundaries.py','tools/probe_p87next_c1.py','tools/probe_fptan_precision.py',
         'tools/run_e8087_reference.py','tools/build_storage.py','verification/arithmetic_reference.py',
         'verification/load_reference.py','verification/round_integer_reference.py','verification/store_reference.py')


def plan():
    for i,r in enumerate(prior_plan()):
        if i%7==0 and r['flags']==32:
            for iem in (0,1):
                yield dict(r,group='P-unmasked',pm=0,iem=iem)
    for pc,rc,seed,sign,style in product((0,2,3),range(4),range(2),range(2),range(6)):
        a=number(sign,-16382,J)
        b=number(0,1,(J,J+1,J+J//2,2*J-1,J,J+77)[style])
        op=3 if style<4 else 2
        if style>=4:
            b=number(0,-1,(J,J+77)[style-4])
        data,tag,flags,unsupported,inc=evaluate(op,a,b,pc,rc,63)
        assert not unsupported
        yield dict(kind='arithmetic',opcode=0xd8c1+8*[0,4,1,6][op],a=a,b=b,pc=pc,rc=rc,
                   prior_c1=seed,expected=data,flags=flags,expected_c1=inc,memory_width=0,
                   group='U-masked',pm=1,iem=1)


def observe(ref,r):
    a,b=r['a'],r['b']
    cw=0x5f|r['pc']<<8|r['rc']<<10|r['pm']<<5|r['iem']<<7
    image=word(cw)+word(0x3000|r['prior_c1']<<9)+word(0xfff)+bytes(8)+a.to_bytes(10,'little')+b.to_bytes(10,'little')+bytes(60)
    m=PrecisionMachine(ref)
    m.put(0x100,image)
    width=r['memory_width'];op=r['opcode']
    body=(b'\xcd\xf6'+fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)
          +b'\xcd\xf2'+fp(op>>8,op&255,0x400 if width else None)+b'\xcd\xf3'+fp(0xdd,0x36,0x200))
    m.run(body)
    before,after=m.get(0x300,94),m.get(0x200,94)
    assert before[:6]==image[:6] and before[14:]==image[14:]
    sw=int.from_bytes(after[2:4],'little')
    actual=int.from_bytes(m.get(0x400,width),'little') if width else int.from_bytes(after[14:24],'little')
    matched=actual==r['expected'] and sw&63==r['flags']
    c1match=(sw>>9&1)==r['expected_c1']
    # Only PC64 RNE/chop, nonzero canonical denormal output. Keep directed
    # U flag policy and reduced-PC underflow disagreements separate.
    u_selected=r['group']=='U-masked' and r['pc']==3 and r['rc'] in (0,3) and (
        r['expected']>>64&32767)==0 and 0<r['expected']&(J-1) and not(r['expected']&J)
    p_selected=r['group']=='P-unmasked'
    qualified=bool(u_selected or p_selected)
    events_expected=['fptan'] if p_selected and not r['iem'] else []
    return dict(r,cw=cw,actual=actual,sw=sw,c1=sw>>9&1,flags_observed=sw&63,
                fields_match=matched,c1_match=c1match,events=m.events,expected_events=events_expected,
                qualified=qualified)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new output under own build required')
    out.mkdir(parents=True)
    sha=lambda data:hashlib.sha256(data).hexdigest()
    hashes={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in SOURCES}
    rows=list(plan())
    frozen=(json.dumps(rows,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    results=[observe(ref,r) for r in rows]
    assert len(results)==522
    assert all(r['fields_match'] and r['c1_match'] and r['events']==r['expected_events']
               for r in results if r['qualified'])
    assert hashes=={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in SOURCES}
    groups={g:dict(cases=len(v),qualified=sum(r['qualified'] for r in v),fields_match=sum(r['fields_match'] for r in v),
                   c1_match=sum(r['c1_match'] for r in v)) for g in ('P-unmasked','U-masked')
            for v in [[r for r in results if r['group']==g]]}
    report=dict(schema='palim8087-round-c1-boundary-software-v1',passed=True,original_chip_tested=False,
                linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha(frozen),source_sha256=hashes,
                groups=groups,rows=results)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(groups),flush=True)


if __name__=='__main__':
    main()
