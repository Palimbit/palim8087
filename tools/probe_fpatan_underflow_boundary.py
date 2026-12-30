# SPDX-License-Identifier: GPL-3.0-or-later
"""Challenge FPATAN underflow ties and the pseudo-denormal promotion."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

J=1 << 63


def expectation(x_sig,y_sig,gap,rc):
    units=Fraction(y_sig,x_sig) * Fraction(2)**(16445-gap)
    floor,tail=divmod(units,1)
    if rc==0:
        increment=tail>=Fraction(1,2)
    else:
        increment=rc==2 and bool(tail)
    result=floor+int(increment)
    return result,('7FFF' if result==0 else 'BFFF'),(32 if result==0 else 48)


def plan():
    rng=Random(0x8087_5F30)
    for gap in (16382,16383,16384,16385,16390,16401,16415,16429,16442,16443,16444,16445,16446,16447):
        operands={}
        for a in (J,J+1,J+(J>>2),J+(J>>1),2*J-1):
            for shift in range(1,6):
                if a>=J+shift:
                    operands[a,a-shift]='near-one'
                if a+shift<2*J:
                    operands[a,a+shift]='near-one'
                operands[a,2*J-shift]='upper-significand'
            scale=Fraction(2)**(16445-gap)
            start=Fraction(J,a)*scale
            end=Fraction(2*J-1,a)*scale
            mid=int(start)+1
            for n in {int(start),mid,int((start+end)/2),int(end),int(end)-1}:
                if n<0:
                    continue
                center=Fraction(2*n+1,2)*a/scale
                b=center.numerator//center.denominator
                for d in (-2,-1,0,1,2):
                    if J<=b+d<2*J:
                        operands[a,b+d]='exact-tie' if d==0 and center==b else 'tie-neighbor'
        for (a,b),family in sorted(operands.items()):
            if Fraction(b,a)*Fraction(2)**(16382-gap)>=1:
                continue
            x_power=rng.randint(gap-16382,16383)
            x,y=normal(x_power,a-J),normal(x_power-gap,b-J)
            for rc in range(4):
                value,tag,flags=expectation(a,b,gap,rc)
                kind='pseudo-denormal' if value==J else family
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,rc=rc,um=1,underflow=True,
                           control=f'{0x3ff | rc<<10:04X}',family=kind,expected=f'{value:020X}',
                           expected_flags=flags,expected_tag=tag)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=[*SOURCE_FILES,'tools/probe_fpatan_underflow_boundary.py']
    hashes=source_hashes(paths)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x60010,segment_gap=64)
    rows=[]
    counts=Counter()
    for idx,row in enumerate(json.loads(frozen),1):
        observed=observe(ref,row)
        agree=(observed['result']==row['expected'] and observed['tag']==row['expected_tag']
               and int(observed['sw'],16)&0x383f==0x3800|row['expected_flags'])
        counts[(row['family'],agree)]+=1
        rows.append(dict(row,**observed,agrees=agree))
        if idx%800==0:
            print(idx,flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    summary={f'{family}-{"agree" if agree else "different"}':count
             for (family,agree),count in sorted(counts.items())}
    report=dict(schema='palim8087-fpatan-underflow-boundary-v1',native_capture=False,
                passed=all(agree for _,agree in counts),summary=summary,sources_sha256=hashes,
                plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],results=rows)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(summary,flush=True)


if __name__=='__main__':
    main()
