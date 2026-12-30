# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare FPATAN vectoring models with original-angle E8087 observations."""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from binary_transcendental_reference import atan_bounds
from load_reference import decode_extended
from tangent_seed_reference import encode

J = 1 << 63


@lru_cache(None)
def angle(i):
    return sum(atan_bounds(Fraction(1,1 << i))) / 2


def vector_result(x,y,width):
    """Greedy positive vectoring, angle reconstruction and residual Padé."""
    def truncate(v):
        return Fraction((v.numerator << width)//v.denominator,1 << width) if width else v

    angle_sum = Fraction(0)
    for i in range(1,16):
        dy = truncate(x/(1 << i))
        if dy <= y:
            x,y = x+truncate(y/(1 << i)),y-dy
            angle_sum += truncate(angle(i))
    residue=y/x
    return angle_sum+residue/(1+residue*residue/3)


def plan():
    rng=Random(0x8087_A731)
    for gap in (0,1,2,3,4,8,12,15,16,17,20,24,27,31,32,33,34):
        pairs={(J+1,J),(J+2,J),(2*J-1,2*J-2)}
        for _ in range(18):
            a=rng.randrange(J+2,2*J)
            b=rng.randrange(J,a if gap==0 else 2*J)
            pairs.add((a,b))
        for a,b in sorted(pairs):
            anchor=rng.randrange(-16000,16001)
            x,y=normal(anchor,a-J),normal(anchor-gap,b-J)
            for pc,rc in product((0,2,3),range(4)):
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,pc=pc,rc=rc,
                           control=f'{0xff | pc<<8 | rc<<10:04X}')


def compare(row,predictions):
    actual=int(row['result'],16)
    pc,rc=row['pc'],row['rc']
    raw_x,raw_y=int(row['x'],16),int(row['y'],16)
    key=(raw_x,raw_y)
    if key not in predictions:
        x,y=decode_extended(raw_x),decode_extended(raw_y)
        ratio=y/x
        assert 0<ratio<1
        lo,hi=atan_bounds(ratio)
        predictions[key]=(lo,hi,ratio,*(vector_result(Fraction(raw_x&(2*J-1),J),
               Fraction(raw_y&(2*J-1),J << row['gap']),width) for width in (0,66,67,70,76)))
    lo,hi,ratio,*values=predictions[key]
    oracle=encode(lo,pc,rc)
    assert oracle==encode(hi,pc,rc)
    result={'exact':oracle,'exact-internal-nearest64':encode(lo,3,0),
            'divide':encode(ratio,3,0)}
    for mode,value in zip(('ideal','q66','q67','q70','q76'),values):
        result[mode]=encode(value,pc,rc)
        result[mode+'-internal-nearest64']=encode(value,3,0)
    return result,{k:v==actual for k,v in result.items()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    out.mkdir(parents=True)
    frozen=canonical_json(list(plan()))
    (out/'plan.json').write_bytes(frozen)
    paths=[*SOURCE_FILES,'tools/probe_fpatan_general_vectoring.py']
    hashes=source_hashes(paths)
    reference=load_reference(start=0x60010,segment_gap=64)
    totals=Counter()
    counts={}
    predictions={}
    results=[]
    for i,row in enumerate(json.loads(frozen),1):
        observed=dict(row,**observe(reference,row))
        choices,matched=compare(observed,predictions)
        group=counts.setdefault(f'{row["gap"]}/pc{row["pc"]}',Counter())
        for c in (totals,group):
            c['total']+=1
            for candidate,ok in matched.items():
                c[candidate]+=int(ok)
            c['stack-and-P']+=int(observed['tag']=='3FFF' and int(observed['sw'],16)&0x383f==0x3820)
        results.append(dict(observed,predicted={k:f'{v:020X}' for k,v in choices.items()}))
        if i%1024==0:
            print(i,flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-general-vectoring-v1',native_capture=False,
                 sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=reference[1]['derived_image_sha256'],totals=totals,
                 counts=counts,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(dict(totals),flush=True)


if __name__=='__main__':
    main()
