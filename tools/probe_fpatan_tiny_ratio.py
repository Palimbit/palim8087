# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe E8087's tiny FPATAN ratio path under all rounding directions."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from tangent_seed_reference import encode
from load_reference import decode_extended

J=1<<63


def campaign():
    rng=Random(0x8087_F364)
    for k in (-16382,-16381,-16380,-1000,-512,-129,-128,-100,-82,-68,-67,-66,-65,-64,-63,-62,-61,-60):
        pairs=set()
        for _ in range(16):
            a,b=rng.randrange(J),rng.randrange(J)
            if k==-16382:
                a,b=min(a,b),max(a,b)
            pairs.add((a,b,'random'))
            if a!=b:
                pairs.add((a,a,'same-significand'))
        pairs.update((0,b,'dyadic') for b in (0,1,2,3,(J>>1)-1,J>>1,J-1))
        pairs.update((a,a+d,'near-unit') for a in (1,J>>1,J-4) for d in (-1,0,1,2))
        for a,b,kind in sorted(pairs):
            if k==-16382 and a>b:
                continue
            ex=rng.randrange(-110,111) if k>=-1000 else rng.randrange(0,501)
            x,y=normal(ex,a),normal(ex+k,b)
            ratio=decode_extended(y)/decode_extended(x)
            for rc in range(4):
                result=encode(ratio,3,rc)
                inexact=decode_extended(result)!=ratio
                yield dict(operation='fpatan', group=kind, x=f'{x:020X}',y=f'{y:020X}',k=k,
                           control=f'{0x3ff|(rc<<10):04X}',expected=f'{result:020X}',
                           expected_P=inexact, expected_C1=decode_extended(result)>ratio)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    plan=list(campaign())
    content=canonical_json(plan)
    paths=source_hashes([*SOURCE_FILES,'tools/probe_fpatan_tiny_ratio.py','verification/tangent_seed_reference.py'])
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(content)
    reference=load_reference()
    summary=Counter()
    results=[]
    for i,row in enumerate(plan,start=1):
        actual=observe(reference,row)
        sw=int(actual['sw'],16)
        quality=(actual['result']==row['expected'], bool(sw&0x20)==row['expected_P'],
                 bool(sw&0x200)==row['expected_C1'])
        summary[row['k'],row['group'],quality]+=1
        results.append(dict(row,**actual))
        if i%480==0:
            print(f'{i}/{len(plan)}',flush=True)
    assert source_hashes(paths)==paths and (out/'plan.json').read_bytes()==content
    stats=[dict(k=k,group=group,result_matches=quality[0],precision_matches=quality[1],c1_matches=quality[2],rows=rows)
           for (k,group,quality),rows in sorted(summary.items())]
    result=dict(schema='palim8087-fpatan-tiny-ratio-v1',native_capture=False,
                plan_sha256=sha256(content).hexdigest(),linked_image_sha256=reference[1]['derived_image_sha256'],
                sources_sha256=paths,summary=stats,results=results)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    for k in sorted({row['k'] for row in stats}):
        these=[row for row in stats if row['k']==k]
        print(k,sum(row['rows'] for row in these),[sum(row['rows'] for row in these if not row[f'{name}_matches'])
                                                   for name in ('result','precision','c1')],flush=True)


if __name__=='__main__':
    main()
