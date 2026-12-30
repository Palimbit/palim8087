# SPDX-License-Identifier: GPL-3.0-or-later
"""Evaluate a shared general logarithm reducer against E8087, without RTL admission."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
from math import isqrt
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from binary_transcendental_reference import bounds
from log_factor_reference import evaluate, reduce
from load_reference import decode_extended
from tangent_seed_reference import encode

J = 1 << 63
MODELS=((None,False),(66,False),(67,False),(67,True),(72,True),(80,True))


def pack(value,pc,rc):
    sign=int(value<0)
    direction=3-rc if sign and rc in (1,2) else rc
    return (sign << 79) | encode(abs(value),pc,direction)


def plan():
    rng=Random(0x8087_F1F9)
    recipes=[]
    for x_exp in (-16000,-512,-2,-1,0,1,2,512,16000):
        for fraction in (1, J-1, rng.randrange(1,J)):
            family='near-power' if fraction in (1,J-1) else 'generic'
            recipes.append(('fyl2x',normal(x_exp,fraction),family))
    for exponent,negative in product((-128,-65,-34,-16,-8,-3,-2),(0,1)):
        for fraction in (0,1,rng.randrange(J)):
            x=normal(exponent,fraction,negative)
            if (1-abs(decode_extended(x)))**2 > Fraction(1, 2):
                family='tiny' if exponent<=-34 else 'generic'
                recipes.append(('fyl2xp1',x,family))
    # The mantissa split occurs at sqrt(2) and the selected factors
    # change close to 2^k/(2^k+1). Sample each neighboring word.
    root=isqrt(2*J*J)
    for distance in (-2,-1,0,1,2):
        for x_exp in (-1,0,7):
            recipes.append(('fyl2x',normal(x_exp,root-J+distance),'sqrt2'))
    for k in range(2,16):
        split=(2*J << k)//((1<<k)+1)
        for distance in (-1,0,1):
            recipes.append(('fyl2x',normal(-1,split-J+distance),'factor'))
    for index,(operation,x,family) in enumerate(recipes):
        for pc,rc in product((0,2,3),range(4)):
            y=normal(index%13-6,rng.randrange(J),(index+pc+rc)%2)
            yield dict(operation=operation,x=f'{x:020X}',y=f'{y:020X}',pc=pc,rc=rc,family=family,
                       control=f'{0xff | pc << 8 | rc << 10:04X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--prior',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    prior=json.loads(args.prior.read_bytes())
    assert source_hashes(prior['sources_sha256'])==prior['sources_sha256']
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    paths=[*SOURCE_FILES,'verification/log_factor_reference.py','tools/probe_log_general_factors.py']
    hashes=source_hashes(paths)
    ref=load_reference(start=0x60010,segment_gap=64)
    observed=[dict(row,**observe(ref,row)) for row in json.loads(frozen)]
    prior_rows=[dict(r,pc=3,rc=0,family='historical') for r in prior['results']
                if r['operation'] in ('fyl2x','fyl2xp1') and r['group']=='defined'
                and r['control']=='03FF' and (r['operation']=='fyl2xp1' or int(r['x'],16)>>79==0)]
    counts=Counter()
    results=[]
    for row in observed+prior_rows:
        op=row['operation']
        raw_x,raw_y=int(row['x'],16),int(row['y'],16)
        x,y=decode_extended(raw_x),decode_extended(raw_y)
        arg=x+1 if op=='fyl2xp1' else x
        pc,rc=row['pc'],row['rc']
        lo,hi=bounds(op,raw_x,raw_y)
        peer=int(row['result'],16)
        exact=pack(lo,pc,rc)
        assert exact==pack(hi,pc,rc),row
        power,inverted,residue,selected=reduce(arg)
        assert 0<=residue<Fraction(1,1 << 15),(row,residue)
        variants={}
        group=f'{op}/{row["family"]}/pc{pc}'
        counts[group,'total']+=1
        counts[group,'exact']+=int(exact==peer)
        for bits,nearest in MODELS:
            value=pack(y*evaluate(arg,bits,nearest),pc,rc)
            name='rational' if bits is None else f'{bits}-{"nearest" if nearest else "floor"}'
            variants[name]=f'{value:020X}'
            counts[group,name]+=int(value==peer)
        counts[group,'status']+=int(int(row['sw'],16)&0x383f==0x3820 and row['tag']=='3FFF')
        results.append(dict(row,math=f'{exact:020X}',variants=variants,factors=selected,power=power,inverted=inverted))
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    summary={}
    for (group,method),n in sorted(counts.items()):
        summary.setdefault(group,{})[method]=n
    numeric=dict(Counter({method:sum(c.get(method,0) for c in summary.values())
                          for method in next(iter(summary.values()))}))
    receipt=dict(schema='palim8087-log-general-factor-model-v1',native_capture=False,
                 sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=ref[1]['derived_image_sha256'],fresh=len(observed),
                 historical=len(prior_rows),summary=summary,totals=numeric,results=results)
    (out/'result.json').write_bytes(canonical_json(receipt)+b'\n')
    print(numeric,flush=True)


if __name__=='__main__':
    main()
