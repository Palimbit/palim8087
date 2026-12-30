# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure the low quotient bits consumed by FPATAN at gaps 24 and 25."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from fpatan_pc53_residue_reference import J, SCALE, cube_floor
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes


def cells():
    rng = Random(0x8087_2425)
    ratios = [Fraction(n,256) for n in range(129,512,8)]
    ratios.extend(Fraction(cube_floor(Fraction(3*k*J**3,2)),J)
                  for k in range(1,6))
    ratios.extend((Fraction(1),Fraction(17,16),Fraction(179,100),Fraction(19,10),Fraction(511,256)))
    for gap,target in product((24,25),ratios):
        # Pick a denominator permitting this ratio for both 64-bit operands.
        left=max(J,int(J/target)+8192)
        right=min(2*J-1,int((2*J-1)/target)-8192)
        a=rng.randrange(left,right)
        q=int(target*SCALE)
        start=(q*a+SCALE-1)//SCALE
        end=((q+1)*a-1)//SCALE
        assert J <= start < end < 2*J
        yield gap,a,q,start,end


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    files=(*SOURCE_FILES,'tools/probe_fpatan_24_25.py','verification/fpatan_pc53_residue_reference.py')
    hashes=source_hashes(files)
    plan=tuple(cells())
    ref=load_reference(start=0x60c40,segment_gap=64)
    records=[]
    observations=[]
    for i,(gap,a,q,start,end) in enumerate(plan):
        points={}
        def sample(b):
            if b not in points:
                exponent=(0,16383,gap-16382)[i%3]
                x,y=normal(exponent,a-J),normal(exponent-gap,b-J)
                row=dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,control=f'{0x2ff | (i%4)<<10:04X}')
                obs=observe(ref,row)
                word=int(obs['result'],16)
                assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
                assert word>>64==16381-gap and word&127==0
                delta=q-(word&(2*J-1))//128
                points[b]=delta
                observations.append(dict(row,**obs,borrow=delta,cell=q,denominator=a))
            return points[b]
        left,right=start,end
        # Find the last borrow. Sample each side independently and retain
        # every observation so a nonmonotone cell can falsify the fit.
        if sample(left)==1 and sample(right)==0:
            while right-left>1:
                middle=(left+right)//2
                if sample(middle):
                    left=middle
                else:
                    right=middle
        for n in (1,4,7,10,13):
            sample(start+(end-start)*n//16)
        s=Fraction(q,SCALE)
        norm=lambda b: str(Fraction(b*SCALE-q*a,a))
        records.append(dict(gap=gap,ratio=str(s),significand=a,seen=len(points),
                            transitions=int(sample(left)==1 and sample(right)==0 and right-left==1),
                            monotonic=all(u>=v for u,v in zip(
                                [v for _,v in sorted(points.items())],[v for _,v in sorted(points.items())][1:])),
                            low=norm(left),high=norm(right),endpoints=[sample(start),sample(end)]))
        if i%40==39:
            print(i+1,flush=True)
    assert source_hashes(files)==hashes
    report=dict(schema='palim8087-fpatan-24-25-cells-v1',native_capture=False,sources_sha256=hashes,
                linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(canonical_json(plan)).hexdigest(),
                cells=records,results=observations)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(records),len(observations),Counter((r['gap'],r['monotonic']) for r in records),flush=True)


if __name__=='__main__':
    main()
