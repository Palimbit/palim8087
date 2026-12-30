# SPDX-License-Identifier: GPL-3.0-or-later
"""Challenge FPATAN's nearest-division interval with exact midpoint neighbors."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from tangent_seed_reference import encode
from load_reference import decode_extended

J=1<<63


def pairs(gap,rng):
    result={}
    for _ in range(8):
        x=J|rng.randrange(J)|1
        y=J|rng.randrange(J)
        result[x,y]='random'
        result[x,x]='dyadic'
        for multiplier in (J,2*J):
            inv=pow(multiplier,-1,x)
            for delta in (-3,-1,0,1,3):
                remainder=x//2+delta
                y=(inv*remainder)%x+(x if multiplier==J else 0)
                if not J<=y<2*J:
                    continue
                assert (y>=x)==(multiplier==J)
                assert (y*multiplier)%x==remainder
                result[x,y]='midpoint-neighbor'
    e=rng.randrange(-14000,14001)
    for (x,y),style in sorted(result.items()):
        yield normal(e,x-J),normal(e-gap,y-J),style


def plan():
    rng=Random(0x8087_F334)
    gaps=(33,*range(34,64),64)
    for gap in gaps:
        for x,y,family in pairs(gap,rng):
            ratio=decode_extended(y)/decode_extended(x)
            for rc in range(4):
                word=encode(ratio,3,rc if gap>=64 else 0)
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,rc=rc,
                           control=f'{0x3ff|rc<<10:04X}',family=family,expected=f'{word:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    hashes=source_hashes([*SOURCE_FILES,'tools/probe_fpatan_ratio_transition.py',
                          'verification/tangent_seed_reference.py','verification/load_reference.py'])
    selection=list(plan())
    encoded=canonical_json(selection)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(encoded)
    reference=load_reference()
    rows=[]
    counts=Counter()
    for n,row in enumerate(selection,start=1):
        result=observe(reference,row)
        assert int(result['sw'],16)&0x383f==0x3820 and result['tag']=='3FFF'
        rows.append(dict(row,**result))
        counts[row['gap'],row['family'],result['result']==row['expected']]+=1
        if n%480==0:
            print(f'{n}/{len(selection)}',flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==encoded
    summary=[dict(gap=gap,family=family,matches=match,rows=n) for (gap,family,match),n in sorted(counts.items())]
    result=dict(schema='palim8087-fpatan-ratio-transition-v1',passed=all(v['matches'] or v['gap']==33 for v in summary),
                native_capture=False,plan_sha256=sha256(encoded).hexdigest(),sources_sha256=hashes,
                linked_image_sha256=reference[1]['derived_image_sha256'],summary=summary,results=rows)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print([dict(gap=gap,mismatches=sum(v['rows'] for v in summary if v['gap']==gap and not v['matches']))
           for gap in gaps_from(summary)],flush=True)


def gaps_from(summary):
    return sorted({row['gap'] for row in summary})


if __name__=='__main__':
    main()
