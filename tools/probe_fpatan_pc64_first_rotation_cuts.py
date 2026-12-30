# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate the lowest raw bit in each first-rotation residue product."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_pc64_first_rotation_reference import J,raw_quotient,residue,result_from_q

LIMIT=1<<66
SEED=0x8087F31A


def operands(q,rng):
    # Invert the exact (before X rounding) rotation ratio. Vary the denominator
    # because adjacent B values can skip several raw quotient cells.
    for _ in range(128):
        hi=(2*J-2)*( (1<<96)-q)//((1<<96)+(q<<30))
        if hi<J:break
        a=rng.randrange(J,hi+1)
        b0=a*((1<<96)+(q<<30))//((1<<96)-q)
        for b in range(max(a,b0-2),min(2*J,b0+4)):
            if raw_quotient(a,b)==q:return a,b
    return None


def floor_square(q):return (q*(q>>33))>>64


def first_square(n):
    lo,hi=0,LIMIT
    while lo<hi:
        q=(lo+hi)//2
        if floor_square(q)<n:lo=q+1
        else:hi=q
    return lo


def plan(seed):
    rng=Random(seed);found={'square':{},'product':{}}
    for _ in range(40000):
        n=rng.randrange(1,1<<35);lo=first_square(n);hi=first_square(n+1)-1
        if lo>=LIMIT:continue
        if len(found['square'])<96 and lo&1 and floor_square(lo)==n:
            # Skip cells where the lower raw bit does not change the result.
            full,other=result_from_q(lo),result_from_q(lo,even_square=True)
            if full!=other and (p:=operands(lo,rng)) is not None:found['square'][p]=(lo,n,full,other)
        if len(found['product'])<96 and hi>=lo:
            den=12*J+n
            # ceil(n*q/D + 1/3) changes at the first odd q beyond a cut.
            k0=(3*n*lo+den)//(3*den);k1=(3*n*hi+den)//(3*den)
            for k in range(k0,k1+1):
                q=((3*k-1)*den)//(3*n)+1
                if not lo<=q<=hi or not q&1:continue
                full,other=result_from_q(q,raw_product=True),result_from_q(q,even_product=True)
                if full!=other and (p:=operands(q,rng)) is not None:found['product'][p]=(q,n,full,other)
        if all(len(v)>=96 for v in found.values()):break
    assert all(len(v)>=64 for v in found.values()), {k:len(v) for k,v in found.items()}
    for family,group in found.items():
        for i,((a,b),(q,n,full,other)) in enumerate(sorted(group.items())):
            anchor=rng.choice((15-16382,16383,0,rng.randrange(-15000,15001)))
            x,y=normal(anchor,a-J),normal(anchor-15,b-J);rc=i%4
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',
                       family=family,raw_q=f'{q:017X}',n=n,predicted=f'{result_from_q(q):020X}',full=f'{full:020X}',even=f'{other:020X}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seed',type=lambda s:int(s,0),default=SEED);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_pc64_first_rotation_cuts.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(paths)
    rows=list(plan(a.seed));frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71400,segment_gap=256);results=[];counts=Counter()
    for row in rows:
        obs=observe(ref,row);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
        family=row['family'];counts[family]+=1;counts[family+'-fractional']+=good and obs['result']==row['predicted'];counts[family+'-full']+=good and obs['result']==row['full'];counts[family+'-even']+=good and obs['result']==row['even'];results.append(dict(row,**obs))
    assert source_hashes(paths)==hashes
    report=dict(schema='palim8087-fpatan-pc64-first-rotation-cuts-v1',native_capture=False,seed=a.seed,sources_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(frozen).hexdigest(),counts=counts,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,flush=True)
if __name__=='__main__':main()
