# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture F2XM1 on the normal/underflow boundary in the guarded reference."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes,fp,word,real80,display80
from probe_f2xm1_reference import ExponentialMachine
from f2xm1_tiny_interval_reference import LOWER,UPPER
from f2xm1_tiny_precision_reference import evaluate_minimum

J=1<<63


def plan():
    rng=Random(0x8087_F201)
    cut=-(-(1<<135)//LOWER)
    assert cut==-(-(1<<135)//UPPER)
    topends={J,J+1,J+2,2*J-3,2*J-2,2*J-1}
    centers=topends|set(range(cut-8,cut+9))
    sigs=centers|{rng.randrange(J,2*J) for _ in range(160)}
    for index,sig in enumerate(sorted(sigs)):
        raw=(1<<64)|sig
        if sig in centers:
            controls=[(pc,rc,um,pm,iem) for pc,rc,um,pm,iem in product((0,2,3),range(4),range(2),range(2),range(2))
                      if (iem or (sig in (J,cut-1,cut)))]
        else:
            controls=[(pc,rc,um,(index>>1)&1,int(index%9!=0)) for pc,rc,um in product((0,2,3),range(4),range(2))
                      if (rc+index)%4 in (0,1)]
        for pc,rc,um,pm,iem in controls:
            cw=0x4f|(pc<<8)|(rc<<10)|(um<<4)|(pm<<5)|(iem<<7)
            data,flags,classification=evaluate_minimum(raw,cw)
            yield dict(raw=f'{raw:020X}',cw=f'{cw:04X}',pc=pc,rc=rc,um=um,pm=pm,iem=iem,
                       outcome=classification,expected=f'{data:020X}',expected_flags=flags,
                       compare_image=sig in (J,cut-2,cut-1,cut,cut+1,2*J-1) and iem)


def capture(reference,row,image=False):
    machine=ExponentialMachine(reference)
    cw=int(row['cw'],16)
    machine.put(0x100,real80(row['raw']))
    machine.put(0x140,word(cw))
    machine.put(0x160,bytes([0xa5])*14)
    machine.put(0x220,bytes([0x5a])*10)
    opcode=(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
            +b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4')
    opcode+=fp(0xdd,0x36,0x2a0) if image else fp(0xdb,0x3e,0x220)
    machine.run(opcode)
    env=machine.get(0x160,14)
    assert int.from_bytes(env[:2],'little')==cw
    data=machine.get(0x2ae if image else 0x220,10)
    return dict(result=display80(data),sw=f'{int.from_bytes(env[2:4],"little"):04X}',
                tag=f'{int.from_bytes(env[4:6],"little"):04X}',events=machine.events)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    files=('tools/probe_f2xm1_minimum_exponent.py','tools/probe_f2xm1_neighborhood.py',
           'tools/probe_f2xm1_reference.py','tools/probe_fptan_precision.py','tools/run_e8087_reference.py',
           'verification/f2xm1_tiny_precision_reference.py','verification/f2xm1_tiny_interval_reference.py',
           'verification/f2xm1_reference.py','verification/load_reference.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference()
    results=[]
    counts=Counter()
    for index,row in enumerate(json.loads(frozen),1):
        actual=capture(reference,row)
        if row['compare_image']:
            assert capture(reference,row,True)==actual,(row,actual)
            counts['save-image']+=1
        assert int(actual['sw'],16)&0x3800==0x3800
        if row['outcome']=='supported':
            flags=row['expected_flags']
            assert (actual['result'],actual['tag'],int(actual['sw'],16)&63)==(row['expected'],'3FFF',flags),(row,actual)
            assert actual['events']==(['f2xm1'] if not row['iem'] and flags&~int(row['cw'],16) else [])
            counts['wrapped-U/P' if flags&16 else 'normal-P']+=1
        else:
            counts[row['outcome']]+=1
        results.append(dict(row,**actual))
        if index%480==0:
            print(index,counts,flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-f2xm1-minimum-exponent-v1',passed=True,native_capture=False,
                plan_sha256=sha256(frozen).hexdigest(),sources_sha256=hashes,counts=dict(counts),
                linked_image_sha256=reference[1]['derived_image_sha256'],results=results)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(counts,flush=True)


if __name__=='__main__':
    main()
