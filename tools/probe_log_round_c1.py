# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify the final-product C1 of the admitted logarithm profile."""
import argparse
from collections import defaultdict
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_p87next_c1 import ROOT
from probe_fptan_precision import PrecisionMachine,load_reference,fp,word
from log_range_reference import admitted,logarithm_offset,fields,DIVISION_BITS,exponent_of
from load_reference import decode_extended
from rounding_reference import round_value


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def predict(x,y,one_plus,cw):
    assert admitted(x,y,one_plus,cw|32)
    pc=cw>>8&3
    rc=cw>>10&3
    offset=logarithm_offset(x,one_plus)
    exp,*_,coefficient=fields(offset,*DIVISION_BITS[pc])
    magnitude=coefficient*Fraction(2)**exp*abs(decode_extended(y))
    sign=(y>>79)^(offset<0)
    magnitude+=Fraction(2)**(exponent_of(magnitude)-131)
    e=exponent_of(magnitude)
    sig,carry,_,inc=round_value(magnitude/Fraction(2)**e,sign,pc,rc)
    return (sign<<79)|((e+carry+16383)<<64)|sig,inc


def observe(ref,r):
    x,y,cw=r['a'],r['b'],r['cw']
    seed=r['prior_c1']
    image=word(cw)+word(0x3000|seed<<9)+word(0xfff)+bytes(8)+x.to_bytes(10,'little')+y.to_bytes(10,'little')+bytes(60)
    m=PrecisionMachine(ref);m.put(0x100,image)
    m.run(b'\xcd\xf6'+fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)
          +b'\xcd\xf2'+fp(0xd9,r['opcode']&255)+b'\xcd\xf3'+fp(0xdd,0x36,0x200))
    before=m.get(0x300,94);after=m.get(0x200,94)
    assert before[:6]==image[:6] and before[14:]==image[14:]
    sw=int.from_bytes(after[2:4],'little')
    tag=int.from_bytes(after[4:6],'little')
    actual=int.from_bytes(after[14:24],'little')
    events=['fptan'] if not cw&32 and not cw&128 else []
    ok=actual==r['expected'] and sw&0x383f==0x3820 and tag==0x3fff and sw>>9&1==r['expected_c1'] and m.events==events
    return dict(r,actual=actual,sw=sw,c1=sw>>9&1,tag=tag,events=m.events,match=ok)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True,type=Path)
    args=p.parse_args();out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output under build required')
    out.mkdir(parents=True)
    receipt=json.loads((ROOT/'evidence/log-precision-exception-20261201.json').read_bytes())
    sources=['tools/probe_log_round_c1.py','verification/log_range_reference.py','verification/log_precision_reference.py',
             'verification/log_pc53_reference.py','verification/load_reference.py','verification/rounding_reference.py',
             'tools/probe_fptan_precision.py','tools/run_e8087_reference.py']
    hashes={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources}
    groups=defaultdict(list)
    archives={}
    for key,parts in [('prior_reference',('archived','holdout')),('reference',('results',))]:
        meta=receipt['evidence'][key];path=Path(meta['path'])
        assert sha(path)==meta['sha256']
        j=json.loads(path.read_bytes())
        archives[key]=dict(path=str(path),sha256=sha(path),counts={})
        for part in parts:
            count=0
            for r in j[part]:
                x,y,cw=int(r['x'],16),int(r['y'],16),int(r['control'],16)
                one=r['operation']=='fyl2xp1'
                data,inc=predict(x,y,one,cw)
                assert f'{data:020X}'==r['result'] and inc==int(r['sw'],16)>>9&1
                pc=cw>>8&3;rc=cw>>10&3
                key2=(one,pc,rc,(x>>79),(y>>79),inc)
                groups[key2].append((x,y,one,cw))
                count+=1
            archives[key]['counts'][part]=count
    rng=Random(0x8087c1f9)
    chosen=[]
    for k,value in sorted(groups.items()):
        chosen.append(rng.choice(value))
    # Include the remaining physical 313F case, exact operands and CW.
    chosen.insert(0,(0x3FE18000000000000000,0x4000C000000000000000,True,0x3ff))
    frozen=[]
    for x,y,one,cw in chosen:
        for seed,pm in product((0,1),(0,1)):
            c=(cw|0xc0|32)-(0 if pm else 32)
            data,inc=predict(x,y,one,c)
            frozen.append(dict(kind='logarithm',group='logarithm-c1',opcode=0xd9f9 if one else 0xd9f1,
                            a=x,b=y,cw=c,pc=c>>8&3,rc=c>>10&3,prior_c1=seed,
                            expected=data,flags=32,expected_c1=inc,memory_width=0,qualified=True))
    plan=(json.dumps(frozen,separators=(',',':'),sort_keys=True)+'\n').encode('ascii')
    (out/'plan.json').write_bytes(plan)
    ref=load_reference()
    rows=[observe(ref,r) for r in frozen]
    assert all(r['match'] for r in rows)
    assert hashes=={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources}
    result=dict(schema='palim8087-log-round-c1-v1',passed=True,original_chip_tested=False,
                archives=archives,archived_matches=sum(sum(x['counts'].values()) for x in archives.values()),
                seeded_cases=len(rows),seeded_matches=len(rows),source_sha256=hashes,
                plan_sha256=hashlib.sha256(plan).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],
                physical_witness_expected=[f"{frozen[0]['expected']:020X}",frozen[0]['expected_c1']],rows=rows)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ('archived_matches','seeded_cases','seeded_matches','physical_witness_expected')}),flush=True)


if __name__=='__main__':
    main()
