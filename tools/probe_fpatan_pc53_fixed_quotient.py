# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast the fixed-scale PC53 FPATAN quotient against adversarial low bits."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

J = 1 << 63


def fixed_word(a,b,gap):
    return ((16381-gap) << 64) | (((b << 52)//a) << 7)


def plan(full_range=False):
    rng=Random(0x8087_D9F3 if full_range else 0x8087_F353)
    gaps=range(30,65) if full_range else (*range(29,36),40,44,47,48,49,50,55,60,61,62,63,64)
    for gap in gaps:
        cases={(J,J):'equal-significands',(J+1,J):'near-equal',(J,J+1):'near-equal',
               (2*J-1,J):'endpoint',(J,2*J-1):'endpoint',(2*J-1,2*J-1):'endpoint'}
        for i in range(9):
            a=rng.randrange(J+8,2*J-8)|1
            inverse=pow(1 << 52,-1,a)
            for rem in (-2,-1,1,2):
                b=(inverse*rem)%a
                if b<J:
                    b+=a
                if J<=b<2*J:
                    cases[a,b]='fixed-cell-neighbor'
            cases[a,rng.randrange(J,2*J)]='independent'
        for a in range(J,J+64,16):
            for d in (-3,-1,0,1,3,2047,2048,2049):
                if a+d>=J:
                    cases[a,a+d]='dyadic-neighbor'
        for (a,b),kind in sorted(cases.items()):
            exponent=rng.choice((gap-16382,16383,0,rng.randint(gap-16382,16383)))
            x,y=normal(exponent,a-J),normal(exponent-gap,b-J)
            for rc in range(4):
                cw=0x2ff | rc<<10
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',pc=2,rc=rc,gap=gap,
                           control=f'{cw:04X}',expected=f'{fixed_word(a,b,gap):020X}',family=kind,
                           below_equal=b<a)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--full-range',action='store_true')
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    out.mkdir(parents=True)
    files=(*SOURCE_FILES,'tools/probe_fpatan_pc53_fixed_quotient.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan(args.full_range)))
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x60010,segment_gap=64)
    rows=[]
    counts={}
    for i,row in enumerate(json.loads(frozen),1):
        measured=observe(ref,row)
        agreed=(measured['result']==row['expected'] and measured['tag']=='3FFF'
                and int(measured['sw'],16)&0x383f==0x3820)
        group=counts.setdefault(str(row['gap']),Counter())
        group['agrees']+=int(agreed)
        group['observed']+=1
        rows.append(dict(row,**measured,agrees=agreed))
        if i%1024==0:
            print(i,flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-pc53-fixed-quotient-v1',native_capture=False,
                 sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),full_range=args.full_range,
                 linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=rows)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts,flush=True)


if __name__=='__main__':
    main()
