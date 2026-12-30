# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent PC64 common-vectoring qualification for masks and final rounding."""
import argparse,json
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_pc64_fixed_vector_corrected_reference import J,MASK,C_OBS,evaluate,vector,pack,residue
SEED=0x8087F3002


def tangent(indices):
    t=Fraction(0)
    for i in indices:
        s=Fraction(1,1<<i);t=(t+s)/(1-t*s)
    return t


def rounded_each(q,path):
    total=residue(q)[2]
    for i in reversed(path):
        total+=C_OBS[i]<<(15-i)
        scale=1<<(total.bit_length()-67+3)
        total=(total+scale//2)//scale*scale
    shift=total.bit_length()-67;v=total>>(3+shift)
    return (16383-16+shift)<<64|v


def plan():
    rng=Random(SEED);pairs={}
    for d in range(16):
        for _ in range(64):
            a=rng.randrange(J+1,2*J);b=rng.randrange(J,a) if d==0 else rng.randrange(a,2*J) if d==15 else rng.randrange(J,2*J)
            pairs[d,a,b]='independent-random'
        if d<15:
            tried=0;found=0
            while found<16 and tried<30000:
                tried+=1;a=rng.randrange(J+1,2*J);b=rng.randrange(J,a if d==0 else 2*J);q,path,_=vector(a,b,d)
                if len(path)>=2 and rounded_each(q,path)!=pack(q,path) and (d,a,b) not in pairs:
                    pairs[d,a,b]='reconstruction-cut';found+=1
            assert found==16,(d,found)
    # Exact rational tangent of a chosen rotation subset, plus neighbors.
    # The greedy controller may select a different subset; that is exactly
    # what the decision boundary should exercise, rather than imposing it.
    masks=set()
    while len(masks)<100:
        steps=tuple(sorted(rng.sample(range(1,16),rng.randrange(1,8))))
        try:t=tangent(steps)
        except ZeroDivisionError:continue
        if 0<t<1:masks.add(steps)
    for steps in sorted(masks):
        t=tangent(steps);e=t.numerator.bit_length()-t.denominator.bit_length();e-=t<Fraction(2)**e
        for d in set((-e,max(0,-e-1))):
            if not 0<=d<=15:continue
            ratio=t*2**d;lo=max(J,(J*ratio.denominator+ratio.numerator-1)//ratio.numerator);hi=min(2*J-1,((2*J-1)*ratio.denominator)//ratio.numerator)
            if lo>hi:continue
            a=rng.randrange(lo,hi+1);b0=ratio.numerator*a//ratio.denominator
            for delta in (-2,-1,0,1,2):
                b=b0+delta
                if J<=b<2*J and (d>0 or b<a) and (d<15 or b>=a):pairs[d,a,b]='rotation-mask-edge'
    for i,((d,a,b),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
        q,path,first=vector(a,b,d);v=evaluate(x,y);assert v
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family,rotations=path,raw_q=f'{q:017X}',predicted=f'{v[0]:020X}',rounded_each=f'{rounded_each(q,path):020X}',first_overflow=first)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_vectoring_qualified.py','tools/probe_round_c1_boundaries.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_fixed_vector_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(sources)
    rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x72000,segment_gap=256);counts=Counter();results=[];fails=[]
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and obs['result']==r['predicted'];key=str(r['gap']);counts[key]+=1;counts[key+'-matches']+=good;counts[r['family']]+=1
        if r['family']=='reconstruction-cut':counts['reconstruction-alt']+=obs['result']==r['rounded_each']
        seen=dict(r,**obs);results.append(seen)
        if not good:fails.append(seen)
        if i%512==0:print(i,len(rows),flush=True)
    seeded=[];rng=Random(SEED+1)
    for d,rc in product(range(16),range(4)):
        choices=[r for r in results if r['gap']==d and r['rc']==rc and r['result']==r['predicted']]
        assert choices,(d,rc)
        r=rng.choice(choices);x,y=(int(r[k],16) for k in ('x','y'))
        for pm,iem,seed in product(range(2),repeat=3):
            req=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=3,rc=rc,prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['result'],16),flags=32,expected_c1=0)
            obs=observe_seeded(ref,req);good=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
            counts['seeded']+=1;counts['seeded-matches']+=good;seeded.append(dict(obs,rotations=r['rotations'],gap=d))
            if not good:fails.append(obs)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-pc64-vectoring-qualified-v1',passed=not fails,native_capture=False,source_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(frozen).hexdigest(),counts=counts,results=results,seeded=seeded,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(fails),fails[:2],flush=True)
if __name__=='__main__':main()
