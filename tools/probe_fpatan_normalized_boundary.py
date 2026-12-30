# SPDX-License-Identifier: GPL-3.0-or-later
"""Challenge the normalized FPATAN divide-only boundary at raw gap 33."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_ratio_transition import SOURCE_FILES
from load_reference import decode_extended
from tangent_seed_reference import encode

J=1<<63
Q=2*J


def plan():
    rng=Random(0x8087_F334_67)
    selected={}
    for _ in range(96):
        x=rng.randrange(J+16,Q)|1
        inverse=pow(Q,-1,x)
        for delta in (-7,-3,-1,0,1,2,4,8):
            y=(inverse*(x//2+delta))%x
            if J<=y<x:
                selected[x,y]='quotient-midpoint'
    for d in range(1,25):
        for k in (d, max(d,2*d-1),rng.randrange(d,2*d)):
            x=(2*Q*d)//(2*k+1)
            for delta in (-2,-1,0,1,2):
                if J<=x+delta-d<x+delta<Q:
                    selected[x+delta,x+delta-d]='near-equal-significands'
    for _ in range(240):
        x=rng.randrange(J+1,Q)
        selected[x,rng.randrange(J,x)]='random'
    for index,((xm,ym),family) in enumerate(sorted(selected.items())):
        e=rng.randrange(-16000,16001)
        x,y=normal(e,xm-J),normal(e-33,ym-J)
        quotient=decode_extended(y)/decode_extended(x)
        assert Fraction(1,1<<34)<=quotient<Fraction(1,1<<33)
        answer=encode(quotient,3,0)
        for rc in (range(4) if family!='random' or index%9==0 else (index%4,)):
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=33,rc=rc,
                       control=f'{0x3ff|rc<<10:04X}',family=family,expected=f'{answer:020X}')
    for x,y in ((0x0DB29370597E3758B475,0x0D91EF03A055C68DBBD1),
                (0x0DB29A7CBCE8E1F46DC3,0x0D91F18027994268BD78)):
        mag=decode_extended(y)/decode_extended(x)
        for rc in range(4):
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=33,rc=rc,
                       control=f'{0x3ff|rc<<10:04X}',family='nonadmitted-witness',
                       expected=f'{encode(mag,3,0):020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    hashes=source_hashes([*SOURCE_FILES,'tools/probe_fpatan_ratio_transition.py',
                         'tools/probe_fpatan_normalized_boundary.py'])
    inputs=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(inputs)
    ref=load_reference()
    rows=[]
    counts=Counter()
    for index,row in enumerate(json.loads(inputs),1):
        actual=observe(ref,row)
        assert int(actual['sw'],16)&0x383f==0x3820 and actual['tag']=='3FFF'
        ok=actual['result']==row['expected']
        assert ok==(row['family']!='nonadmitted-witness'),(row,actual)
        rows.append(dict(row,**actual))
        counts[row['family']]+=1
        if index%512==0:
            print(index,counts,flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==inputs
    report=dict(schema='palim8087-fpatan-normalized-boundary-v1',passed=True,native_capture=False,
                plan_sha256=sha256(inputs).hexdigest(),sources_sha256=hashes,
                linked_image_sha256=ref[1]['derived_image_sha256'],counts=dict(counts),results=rows)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(counts,flush=True)


if __name__=='__main__':
    main()
