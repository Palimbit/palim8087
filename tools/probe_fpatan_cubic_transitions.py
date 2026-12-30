# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure FPATAN cubic transitions across quotient fractions and scales."""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import ceil
from pathlib import Path
from random import Random

from build_storage import is_build_output
from fpatan_pc53_24_25_reference import J, PREFIX_SCALE, SCALE, thresholds
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_cubic_transitions.py',
             'verification/fpatan_pc53_24_25_reference.py')
    hashes=source_hashes(sources)
    rng=Random(0x8087_24F5)
    ref=load_reference(start=0x61500,segment_gap=80)
    raw=[]
    roots=[]
    for gap in (24,25):
        for count,prefix in enumerate(thresholds(gap),1):
            bounds=[]
            for index,(part,rc) in enumerate(zip((1,3,5,7),range(4))):
                a=J+rng.randrange(J//64)
                exponent=(0,gap-16382,16383,-221)[index]
                values={}
                def observe_octant(q):
                    if q not in values:
                        octants=Fraction(q)+Fraction(count,8)+Fraction(part,64)
                        b=ceil(octants*a/SCALE)
                        assert J<=b<2*J and 8*b*SCALE//a==8*q+count
                        x,y=normal(exponent,a-J),normal(exponent-gap,b-J)
                        row=dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,
                                 control=f'{0x2ff|rc<<10:04X}',count=count)
                        obs=observe(ref,row)
                        word=int(obs['result'],16)
                        assert (word>>64)==16381-gap and word&127==0
                        assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
                        borrow=q-((word&(2*J-1))>>7)
                        assert borrow in (0,1)
                        values[q]=b,borrow
                        raw.append(dict(row,**obs,borrow=borrow,ratio=str(Fraction(b,a))))
                    return values[q]
                left,right=(prefix-1)*SCALE//PREFIX_SCALE,(prefix+2)*SCALE//PREFIX_SCALE
                assert observe_octant(left)[1]==0 and observe_octant(right)[1]==1
                for q in (left+(right-left)//4,left+3*(right-left)//4):
                    observe_octant(q)
                while right-left>1:
                    mid=(left+right)//2
                    if observe_octant(mid)[1]:
                        right=mid
                    else:
                        left=mid
                ordered=[entry for _,entry in sorted(values.items())]
                assert all(first[1]<=second[1] for first,second in zip(ordered,ordered[1:]))
                lower=Fraction(observe_octant(left)[0],a)
                upper=Fraction(observe_octant(right)[0],a)
                bounds.append(dict(rc=rc,denominator=a,lower=str(lower),upper=str(upper)))
            lowers=[Fraction(row['lower']) for row in bounds]
            uppers=[Fraction(row['upper']) for row in bounds]
            roots.append(dict(gap=gap,count=count,prefix=prefix,windows=bounds,
                              hull=[str(min(lowers)),str(max(uppers))],
                              common=[str(max(lowers)),str(min(uppers))],
                              compatible=max(lowers)<min(uppers)))
    assert source_hashes(sources)==hashes
    receipt=dict(schema='palim8087-fpatan-cubic-transitions-v1',native_capture=False,sources_sha256=hashes,
                 linked_image_sha256=ref[1]['derived_image_sha256'],thresholds=roots,results=raw)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(receipt)+b'\n')
    print(len(raw),[(r['gap'],r['count'],r['compatible']) for r in roots],flush=True)


if __name__=='__main__':
    main()
