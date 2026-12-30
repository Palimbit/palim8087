# SPDX-License-Identifier: GPL-3.0-or-later
"""Locate FPATAN coefficient transitions while holding one result octant."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import isqrt
import json
from pathlib import Path

from build_storage import is_build_output
from fpatan_pc53_residue_reference import J, SCALE, cube_floor
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_coefficient_thresholds.py',
           'verification/fpatan_pc53_residue_reference.py')
    hashes=source_hashes(paths)
    ref=load_reference(start=0x60580,segment_gap=96)
    observations=[]
    transitions=[]
    counts=Counter()
    for (gap,octant,source),(index,a) in product(
        [(24,k,'cube') for k in range(1,6)]+[(25,1,'cube'),(29,0,'square'),(30,0,'square')],
        enumerate((J,J+1,J+0x104E1235D47,J+J//67),1),
    ):
        if gap==29:
            a += J//2
        if source=='cube':
            factor=Fraction(3*octant*a**3,2) * (4 if gap==25 else 1)
            exact=cube_floor(factor)
        else:
            exact=isqrt((2*a*a) if gap==30 else a*a//2)
        center=exact*SCALE//a
        samples={}
        def classify(cell):
            if cell not in samples:
                b=int(Fraction((16*cell+2*octant+1)*a,16*SCALE))
                fixed=8*b*SCALE//a
                assert fixed==8*cell+octant and J<=b<2*J
                exponent=(0,16383,gap-16382,0)[index-1]
                x,y=normal(exponent,a-J),normal(exponent-gap,b-J)
                row=dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,
                         control=f'{0x2ff | (index%4)<<10:04X}')
                obs=observe(ref,row)
                assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
                raw=int(obs['result'],16)
                assert raw>>64==16381-gap and raw&127==0
                borrow=cell-(raw&(2*J-1))//128
                assert borrow in (0,1),(row,obs,cell,borrow)
                samples[cell]=(b,borrow)
                observations.append(dict(row,**obs,borrow=borrow,delta_significand=b-exact))
            return samples[cell]
        low,high=center-(1<<20),center+(1<<20)
        for _ in range(12):
            if classify(low)[1]==0 and classify(high)[1]==1:
                break
            width=high-low
            low,high=low-width,high+width
        else:
            counts[f'{gap}/unresolved']+=1
            transitions.append(dict(gap=gap,octant=octant,denominator=f'{a:016X}',
                                    theoretical_floor=exact,unresolved=True,
                                    endpoints=[classify(low),classify(high)]))
            continue
        while high-low>1:
            mid=(high+low)//2
            if classify(mid)[1]:
                high=mid
            else:
                low=mid
        lower,upper=classify(low)[0],classify(high)[0]
        counts[str(gap)]+=1
        transitions.append(dict(gap=gap,octant=octant,denominator=f'{a:016X}',
                                theoretical_floor=exact,low=lower,high=upper,
                                difference=(lower-exact,upper-exact),
                                normalized=(str(Fraction(lower,a)),str(Fraction(upper,a)))))
    assert source_hashes(paths)==hashes
    report=dict(schema='palim8087-fpatan-coefficient-thresholds-v1',native_capture=False,
                linked_image_sha256=ref[1]['derived_image_sha256'],sources_sha256=hashes,
                transitions=transitions,counts=counts,observations=observations)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(transitions),len(observations),flush=True)


if __name__=='__main__':
    main()
